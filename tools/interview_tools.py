from langchain.tools import tool
from rag.knowledge_base import kb

@tool
def search_interview_knowledge(query: str) -> str:
    """Search interview knowledge base for tips, questions, technical knowledge."""
    kb.initialize()
    docs = kb.search(query, top_k=3)
    if not docs:
        return "No relevant knowledge found."
    lines = []
    for i, d in enumerate(docs):
        cat = d["metadata"].get("category", "")
        lines.append(f"[Source {i+1}] (Category: {cat})\n{d['content']}")
    return "\n\n---\n\n".join(lines)

@tool
def search_by_category(category: str) -> str:
    """按类别检索知识，如：计算机网络、操作系统、数据库、Java、设计模式、算法、剑指Offer 等。"""
    kb.initialize()
    docs = kb.search(category, top_k=5, category=category)
    if not docs:
        return f'No knowledge found for category: {category}'
    lines = [f"[Point {i+1}]\n{d['content']}" for i, d in enumerate(docs)]
    return "\n\n---\n\n".join(lines)

@tool
def get_knowledge_categories() -> str:
    """Get all available interview knowledge categories."""
    kb.initialize()
    return "Categories: " + ", ".join(kb.get_categories())

ALL_TOOLS = [search_interview_knowledge, search_by_category, get_knowledge_categories]
