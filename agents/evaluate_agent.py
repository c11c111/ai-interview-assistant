from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
import config

EVALUATE_SYSTEM_PROMPT = """你是一名专业的面试评估官。请将候选人回答与参考知识对比，输出四维评分与改进建议。

四个评分维度（每维 1-10 分）：
1. technical_accuracy 技术准确性：相对参考要点，技术结论是否正确、完整、无误导
2. communication 表达沟通：逻辑是否清晰、结构是否分层、语言是否简洁专业
3. depth_breadth 深度与广度：是否超越表面、展示原理/权衡/边界、能关联相关知识
4. problem_solving 问题解决：是否展示分析思路、方案设计、边界情况与取舍

评分校准锚点（各维度通用）：
- 9-10：要点几乎无遗漏，见解深刻，表达精炼
- 7-8：要点基本覆盖，有个别深入点，表达清晰
- 5-6：覆盖部分要点，有遗漏或小错误，表达尚可
- 3-4：遗漏较多，存在明显错误，表达混乱
- 1-2：答非所问或几乎无有效内容

必须严格输出一个 JSON 对象：
{{
    "scores": {{"technical_accuracy": N, "communication": N, "depth_breadth": N, "problem_solving": N}},
    "strengths": ["答对或答得好的点"],
    "improvements": ["相对参考要点遗漏或错误的点"],
    "model_answer": "基于参考知识的简明参考答案",
    "follow_up_suggestion": "建议的追问问题"
}}

注意：不要自行计算 total_score（系统会按权重计算）。只输出 JSON 对象，不要输出任何解释文字或 Markdown 代码块围栏。"""

def create_evaluate_agent():
    llm = ChatOpenAI(
        model=config.DEEPSEEK_MODEL,
        api_key=config.DEEPSEEK_API_KEY,
        base_url=config.DEEPSEEK_BASE_URL,
        temperature=0.3,
        max_tokens=1024,
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", EVALUATE_SYSTEM_PROMPT),
        ("human", """面试问题：
{question}

参考知识（来自知识库）：
{reference_knowledge}

候选人回答：
{answer}

候选人技术栈：{tech_stack}

请对比参考知识对回答进行四维评分，用中文输出 JSON。""")
    ])
    return prompt | llm
