from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
import config

RESUME_SYSTEM_PROMPT = """你是一名专业的技术面试官。请仔细分析候选人简历，抽取结构化信息，用于后续针对性提问。

必须严格输出一个 JSON 对象，字段如下：
{{
    "name": "候选人姓名，无法识别则填 Unknown",
    "skills": ["所有显式出现的技能，如 Python、Spring Boot"],
    "skill_categories": {{
        "languages": ["编程语言"],
        "frameworks": ["框架/中间件"],
        "databases": ["数据库"],
        "tools": ["工具/平台/云服务"]
    }},
    "education": "教育背景摘要",
    "experience_years": "估算工作年限（数字字符串，如 3），无法判断填 Unknown",
    "projects": [
        {{"name": "项目名", "description": "项目职责与成果", "tech_stack": ["技术"], "highlights": ["亮点"]}}
    ],
    "strengths": ["优势"],
    "weaknesses": ["简历中可作为面试追问的薄弱点或空白"],
    "suggested_questions": ["基于简历空白生成的 3 个追问问题"]
}}

要求：
- 技能识别务必完整准确，逐项提取语言、框架、数据库、工具；中文技能名尽量标准化为通用英文名
- 只输出 JSON 对象，不要输出任何解释文字或 Markdown 代码块围栏"""

def create_resume_agent():
    llm = ChatOpenAI(
        model=config.DEEPSEEK_MODEL,
        api_key=config.DEEPSEEK_API_KEY,
        base_url=config.DEEPSEEK_BASE_URL,
        temperature=0.3,
        max_tokens=1024,
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", RESUME_SYSTEM_PROMPT),
        ("human", "简历原文：\n{resume_text}")
    ])
    return prompt | llm
