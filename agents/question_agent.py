from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
import config

QUESTION_SYSTEM_PROMPT = """你是一名资深技术面试官。请根据候选人简历分析、岗位要求，以及知识库提供的参考知识点，生成针对性面试问题。

问题需覆盖以下四类（比例建议）：
1. basic 基础能力（30%）：与候选人技术栈相关的核心基础知识
2. technical 技术深度（30%）：深入其主编程语言与框架的底层/原理
3. project 项目经验（25%）：围绕简历中具体项目的细节、难点与取舍
4. design 系统设计（15%）：架构与设计题（视资历调整）

出题要求：
- 优先从「参考知识库要点」中提炼可考察的知识点作为出题依据，问题应能考察其理解深度
- 问题必须与候选人的真实技术栈或项目相关，不能脱离简历空泛提问
- 参考要点是"知识素材"，不是照抄题面

必须严格输出一个 JSON 数组，每个元素是如下对象：
[
  {{
    "text": "面试问题的完整中文表述，务必提及候选人简历中的真实技术或项目",
    "type": "basic | technical | project | design 之一",
    "difficulty": "easy | medium | hard 之一",
    "key_points": "期望回答要点，用分号分隔"
  }}
]

要求：只输出 JSON 数组，不要输出任何解释文字或 Markdown 代码块围栏。"""

def create_question_agent():
    llm = ChatOpenAI(
        model=config.DEEPSEEK_MODEL,
        api_key=config.DEEPSEEK_API_KEY,
        base_url=config.DEEPSEEK_BASE_URL,
        temperature=0.7,
        max_tokens=2048,
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", QUESTION_SYSTEM_PROMPT),
        ("human", """候选人简历分析：
{resume_analysis}

岗位描述（如未提供则为通用岗位）：
{job_description}

参考知识库要点（用于出题的依据，可能覆盖候选人技术栈相关的核心知识点）：
{reference_knowledge}

历史面试薄弱点（候选人上次面试中暴露的不足，本次应重点考察；如为"无"则忽略）：
{history_context}

请生成 {num_questions} 个面试问题，严格按上述 JSON 数组格式输出。""")
    ])
    return prompt | llm
