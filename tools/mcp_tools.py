from langchain.tools import tool


@tool
def web_search_technical(query: str) -> str:
    """Search the web for technical interview answers when the knowledge base lacks information."""
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query + ' interview questions answers', max_results=5))
        if not results:
            return 'No search results found.'
        lines = []
        for item in results:
            lines.append(f"[{item['title']}]\n{item['body']}")
        return '\n\n---\n\n'.join(lines)
    except Exception as exc:
        return f'Search failed: {str(exc)}'


WEB_TOOLS = [web_search_technical]
