"""LangGraph-based Multi-Agent Orchestrator for AI Interview Assistant."""
import json
from typing import TypedDict, Annotated, Sequence

from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage

from agents.resume_agent import create_resume_agent
from agents.question_agent import create_question_agent
from agents.evaluate_agent import create_evaluate_agent
from agents.report_agent import create_report_agent
from rag.knowledge_base import kb
from llm.json_utils import extract_json
import config


class InterviewState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    resume_text: str
    job_description: str
    resume_analysis: str
    history_context: str
    questions: list
    current_question_index: int
    evaluations: list
    final_report: str


def _make_question(text, qtype="general", difficulty="medium", key_points=""):
    return {
        "text": (text or "").strip(),
        "type": qtype or "general",
        "difficulty": difficulty or "medium",
        "key_points": key_points or "",
    }


def _weighted_total(scores):
    """按 config.EVAL_WEIGHTS 计算加权总分。

    - 有配置权重时按权重加权；未覆盖的维度按等权补齐
    - 无配置权重时退化为四维等权平均
    """
    weights = getattr(config, "EVAL_WEIGHTS", {})
    if not isinstance(scores, dict):
        return 0.0

    numeric = {k: float(v) for k, v in scores.items() if isinstance(v, (int, float))}
    if not numeric:
        return 0.0
    if not weights:
        return round(sum(numeric.values()) / len(numeric), 2)

    total = 0.0
    used_weight = 0.0
    for key, w in weights.items():
        if key in numeric:
            total += numeric[key] * w
            used_weight += w
    rest = [v for k, v in numeric.items() if k not in weights]
    if used_weight < 1.0 and rest:
        total += (sum(rest) / len(rest)) * (1.0 - used_weight)
    elif used_weight == 0 and rest:
        total = sum(rest) / len(rest)
    return round(total, 2)


class InterviewOrchestrator:
    def __init__(self):
        self.init_graph = self._build_init_graph()

    # ---------- LangGraph 初始化流程 ----------
    def _build_init_graph(self):
        workflow = StateGraph(InterviewState)
        workflow.add_node("analyze_resume", self._analyze_resume)
        workflow.add_node("generate_questions", self._generate_questions)
        workflow.set_entry_point("analyze_resume")
        workflow.add_edge("analyze_resume", "generate_questions")
        workflow.add_edge("generate_questions", END)
        return workflow.compile()

    def _analyze_resume(self, state):
        agent = create_resume_agent()
        result = agent.invoke({"resume_text": state["resume_text"]})
        content = result.content if hasattr(result, "content") else str(result)
        parsed = extract_json(content)
        # 优先存结构化 JSON，失败则保留原文（含前后杂质），保证下游仍可解析
        analysis = json.dumps(parsed, ensure_ascii=False) if parsed is not None else content
        return {
            "resume_analysis": analysis,
            "current_question_index": 0,
            "evaluations": [],
            "questions": [],
        }

    def _generate_questions(self, state):
        # RAG：根据候选人技能 + 岗位，检索相关知识作为出题依据
        kb.initialize()
        topic_query = self._build_topic_query(state)
        kb_docs = kb.search(topic_query, top_k=6, min_score=0.30)
        if not kb_docs:
            kb_docs = kb.search(topic_query, top_k=5)
        if kb_docs:
            ref_lines = []
            for i, d in enumerate(kb_docs):
                cat = d["metadata"].get("category", "")
                title = d["metadata"].get("title", "")
                content = d["content"]
                if len(content) > 600:
                    content = content[:600] + "……"
                ref_lines.append(f"[要点{i + 1}] (类别: {cat}｜主题: {title})\n{content}")
            reference_knowledge = "\n\n".join(ref_lines)
        else:
            reference_knowledge = "（知识库暂无相关参考，请按通用面试知识出题）"

        agent = create_question_agent()
        result = agent.invoke({
            "resume_analysis": state["resume_analysis"],
            "job_description": state.get("job_description", "通用岗位"),
            "reference_knowledge": reference_knowledge,
            "history_context": state.get("history_context", "") or "无",
            "num_questions": config.MAX_QUESTIONS,
        })
        text = result.content if hasattr(result, "content") else str(result)
        questions = self._parse_questions(text)
        return {"questions": questions}

    def _build_topic_query(self, state):
        """从简历分析中提取技能 + 岗位描述，构造知识库检索 query。"""
        parts = []
        try:
            parsed = json.loads(state.get("resume_analysis", "{}"))
            if isinstance(parsed, dict):
                skills = parsed.get("skills") or []
                if isinstance(skills, list):
                    parts.extend(str(s) for s in skills)
        except Exception:
            pass
        jd = (state.get("job_description") or "").strip()
        if jd and jd != "通用岗位":
            parts.append(jd)
        return " ".join(parts) or "Java Python MySQL 数据库 计算机网络 操作系统 算法"

    # ---------- 问题解析：JSON 优先，前缀回退 ----------
    def _parse_questions(self, text):
        questions = self._parse_questions_json(text)
        return questions if questions else self._parse_questions_legacy(text)

    def _parse_questions_json(self, text):
        parsed = extract_json(text)
        if isinstance(parsed, dict):
            for key in ("questions", "data", "result", "items"):
                if isinstance(parsed.get(key), list):
                    parsed = parsed[key]
                    break
        if not isinstance(parsed, list):
            return []

        out = []
        for item in parsed:
            if isinstance(item, str):
                q = _make_question(item)
            elif isinstance(item, dict):
                text_val = item.get("text") or item.get("question") or item.get("content") or ""
                key_points = item.get("key_points", "") or item.get("expected_points", "") or ""
                if isinstance(key_points, list):
                    key_points = "；".join(str(x) for x in key_points)
                q = _make_question(
                    text_val,
                    qtype=item.get("type", "general"),
                    difficulty=item.get("difficulty", "medium"),
                    key_points=str(key_points),
                )
            else:
                continue
            if q["text"]:
                out.append(q)
        return out[:config.MAX_QUESTIONS]

    def _parse_questions_legacy(self, text):
        lines = (text or "").strip().split("\n")
        questions = []
        current = None
        for line in lines:
            line = line.strip()
            if not line:
                continue
            is_new = False
            for prefix in ["1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9.", "10."]:
                if line.startswith(prefix) and (" " in line[:6] or len(line) < 10 or "**" in line[:20]):
                    is_new = True
                    break
            if is_new:
                if current:
                    questions.append(current)
                current = _make_question(line)
            elif current:
                current["key_points"] += line + " "
        if current:
            questions.append(current)
        if questions:
            return questions
        return [_make_question("请做自我介绍", qtype="general", difficulty="easy")]

    # ---------- 面试主流程 ----------
    def start_interview(self, resume_text, job_description="", history_context=""):
        result = self.init_graph.invoke({
            "resume_text": resume_text,
            "job_description": job_description,
            "history_context": history_context,
        })
        return {
            "resume_analysis": result.get("resume_analysis", ""),
            "questions": result.get("questions", []),
            "current_question_index": 0,
            "evaluations": [],
        }

    def evaluate_answer(self, state, answer, question_index):
        questions = state.get("questions", [])
        if question_index >= len(questions):
            return state
        question = questions[question_index]
        q_text = question.get("text", str(question)) if isinstance(question, dict) else str(question)

        # 提取技术栈作为评分上下文
        tech_stack = "未指定"
        try:
            parsed = json.loads(state.get("resume_analysis", "{}"))
            if isinstance(parsed, dict):
                skills = parsed.get("skills", [])
                if isinstance(skills, list) and skills:
                    tech_stack = ", ".join(str(s) for s in skills)
        except Exception:
            pass

        # RAG：带相似度阈值检索；无命中时放宽重试
        kb.initialize()
        kb_docs = kb.search(q_text, top_k=5, min_score=0.35)
        if not kb_docs:
            kb_docs = kb.search(q_text, top_k=3, min_score=None)

        if kb_docs:
            ref_lines = []
            for i, d in enumerate(kb_docs):
                cat = d["metadata"].get("category", "")
                score = d.get("score", "")
                ref_lines.append(f"[参考{i + 1}] (类别: {cat}, 相似度: {score})")
                ref_lines.append(d["content"])
            reference_knowledge = "\n\n".join(ref_lines)
        else:
            reference_knowledge = "知识库中未找到相关参考，请依据你的通用专业知识进行评价。"

        agent = create_evaluate_agent()
        result = agent.invoke({
            "question": q_text,
            "answer": answer,
            "tech_stack": tech_stack,
            "reference_knowledge": reference_knowledge,
        })
        eval_text = result.content if hasattr(result, "content") else str(result)
        evaluation = extract_json(eval_text)
        if not isinstance(evaluation, dict):
            evaluation = {"raw": eval_text}

        # 系统侧按权重计算总分，避免依赖 LLM 算术
        scores = evaluation.get("scores", {})
        if isinstance(scores, dict) and scores:
            evaluation["total_score"] = _weighted_total(scores)
        elif "total_score" not in evaluation:
            evaluation["total_score"] = None

        evaluations = state.get("evaluations", []) + [{
            "question": q_text,
            "answer": answer,
            "evaluation": evaluation,
            "question_index": question_index,
        }]
        return {
            **state,
            "evaluations": evaluations,
            "current_question_index": question_index + 1,
        }

    def generate_report(self, state):
        evals = state.get("evaluations", [])
        if not evals:
            return {"final_report": "暂无评估数据。"}

        dims = ["technical_accuracy", "communication", "depth_breadth", "problem_solving"]
        dim_labels = {
            "technical_accuracy": "技术准确性",
            "communication": "表达沟通",
            "depth_breadth": "深度与广度",
            "problem_solving": "问题解决",
        }
        dim_sums = {d: [] for d in dims}
        totals = []
        summary_lines = []
        for i, e in enumerate(evals):
            ev = e.get("evaluation", {})
            scores = ev.get("scores", {}) if isinstance(ev.get("scores"), dict) else {}
            ts = ev.get("total_score")
            if isinstance(ts, (int, float)):
                totals.append(ts)
            for d in dims:
                v = scores.get(d)
                if isinstance(v, (int, float)):
                    dim_sums[d].append(v)
            q_text = e.get("question", "")[:50]
            summary_lines.append(f"Q{i + 1}: {q_text}... | 总分 {ts}/10")

        avg_total = sum(totals) / len(totals) if totals else 0.0
        dim_avg = {d: (sum(v) / len(v) if v else None) for d, v in dim_sums.items()}
        dim_text = "\n".join(
            f"  {dim_labels[d]}：{round(a, 1) if a is not None else 'N/A'}/10"
            for d, a in dim_avg.items()
        )
        summary = (
            f"平均总分：{avg_total:.1f}/10\n"
            f"四维平均分：\n{dim_text}\n\n"
            f"逐题得分：\n" + "\n".join(summary_lines)
        )

        agent = create_report_agent()
        result = agent.invoke({
            "resume_analysis": state.get("resume_analysis", ""),
            "evaluation_summary": summary,
        })
        report = result.content if hasattr(result, "content") else str(result)
        return {"final_report": report}


orchestrator = InterviewOrchestrator()