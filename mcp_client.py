"""MCP client manager for interview assistant tools."""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcp_servers import MCPClient


class MCPClientManager:
    def __init__(self):
        self.rag = None
        self.talent = None
        self.web = None
        self._connected = False
        self._loop = None

    async def connect_all(self):
        python = sys.executable
        self.rag = MCPClient([python, '-u', '-m', 'mcp_servers.rag_server'])
        await self.rag.connect()
        self.talent = MCPClient([python, '-u', '-m', 'mcp_servers.talent_server'])
        await self.talent.connect()
        self.web = MCPClient([python, '-u', '-m', 'mcp_servers.web_search_server'])
        await self.web.connect()
        self._connected = True
        self._loop = asyncio.get_event_loop()

    async def close_all(self):
        for client in (self.rag, self.talent, self.web):
            if client:
                try:
                    await client.close()
                except Exception:
                    pass
        self._connected = False

    async def search_interview_knowledge(self, query: str) -> str:
        return await self.rag.call_tool('search_interview_knowledge', {'query': query})

    async def search_by_category(self, category: str) -> str:
        return await self.rag.call_tool('search_by_category', {'category': category})

    async def get_knowledge_categories(self) -> str:
        return await self.rag.call_tool('get_knowledge_categories', {})

    async def query_talent_pool_stats(self) -> str:
        return await self.talent.call_tool('query_talent_pool_stats', {})

    async def search_talent_pool(self, query: str) -> str:
        return await self.talent.call_tool('search_talent_pool', {'query': query})

    async def web_search_technical(self, query: str) -> str:
        return await self.web.call_tool('web_search_technical', {'query': query})


mcp_manager = MCPClientManager()
