from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
import config

REPORT_SYSTEM_PROMPT = """You are a professional interview report writer. Generate a comprehensive interview evaluation report.

The report should include:
1. Overall Assessment (score + summary paragraph)
2. Detailed Scores by Dimension (table format)
3. Knowledge Strengths (specific areas)
4. Areas for Improvement (actionable advice)
5. Recommended Study Plan (specific resources and timeline)
6. Hiring Recommendation (strong hire / hire / borderline / not recommended)

Use professional but encouraging tone. Output in Chinese. Use Markdown formatting."""

def create_report_agent():
    llm = ChatOpenAI(
        model=config.DEEPSEEK_MODEL,
        api_key=config.DEEPSEEK_API_KEY,
        base_url=config.DEEPSEEK_BASE_URL,
        temperature=0.5,
        max_tokens=2048,
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", REPORT_SYSTEM_PROMPT),
        ("human", """Candidate Info:
{resume_analysis}

Interview Results:
{evaluation_summary}

Generate a final interview evaluation report in Chinese with Markdown formatting.""")
    ])
    return prompt | llm
