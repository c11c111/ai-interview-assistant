"""Web search MCP server for supplementary technical interview answers."""

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mcp_servers import MCPServer


class WebSearchServer(MCPServer):
    def __init__(self):
        super().__init__('web-search', '1.0.0')

    def _list_tools(self):
        return [
            {
                'name': 'web_search_technical',
                'description': 'Search the web for technical interview answers and recent information.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'query': {'type': 'string', 'description': 'Technical question or topic'}
                    },
                    'required': ['query']
                }
            }
        ]

    async def _call_tool(self, name: str, arguments: dict) -> str:
        if name == 'web_search_technical':
            return self._search(arguments.get('query', ''))
        return f'Unknown tool: {name}'

    def _search(self, query: str) -> str:
        if not query:
            return 'Please provide a query.'
        try:
            from duckduckgo_search import DDGS
            with DDGS() as ddgs:
                results = list(ddgs.text(query + ' interview questions answers', max_results=5))
            if results:
                lines = [f'Found {len(results)} web results']
                for i, item in enumerate(results):
                    lines.append(f"\n[{i + 1}] {item.get('title', 'Untitled')}")
                    lines.append(f"    {item.get('body', '')[:300]}")
                    if item.get('href'):
                        lines.append(f"    {item.get('href')}")
                return '\n'.join(lines)
        except Exception:
            pass
        return 'No web results found. Check network availability or API configuration.'


if __name__ == '__main__':
    server = WebSearchServer()
    asyncio.run(server.run())
