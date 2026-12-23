"""RAG knowledge MCP server for interview preparation."""

import asyncio
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mcp_servers import MCPServer
from rag.knowledge_base import kb
from tools.interview_tools import (
    get_knowledge_categories,
    search_by_category,
    search_interview_knowledge,
)


class RAGKnowledgeServer(MCPServer):
    def __init__(self):
        super().__init__('rag-knowledge', '1.0.0')
        old_stdout = sys.stdout
        sys.stdout = io.StringIO()
        try:
            kb.initialize()
        finally:
            sys.stdout = old_stdout

    def _list_tools(self):
        return [
            {
                'name': 'search_interview_knowledge',
                'description': 'Search interview knowledge and return the top 3 reference fragments.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'query': {'type': 'string', 'description': 'Interview question or technical topic'}
                    },
                    'required': ['query']
                }
            },
            {
                'name': 'search_by_category',
                'description': 'Search interview knowledge by a specific category.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'category': {'type': 'string', 'description': 'Knowledge category'}
                    },
                    'required': ['category']
                }
            },
            {
                'name': 'get_knowledge_categories',
                'description': 'List all available interview knowledge categories.',
                'inputSchema': {'type': 'object', 'properties': {}, 'required': []}
            },
        ]

    async def _call_tool(self, name: str, arguments: dict) -> str:
        if name == 'search_interview_knowledge':
            result = search_interview_knowledge.invoke({'query': arguments.get('query', '')})
            return str(result) if result else 'No relevant knowledge found.'
        if name == 'search_by_category':
            result = search_by_category.invoke({'category': arguments.get('category', '')})
            return str(result) if result else 'No knowledge found in this category.'
        if name == 'get_knowledge_categories':
            return str(get_knowledge_categories.invoke({}))
        return f'Unknown tool: {name}'


if __name__ == '__main__':
    server = RAGKnowledgeServer()
    asyncio.run(server.run())
