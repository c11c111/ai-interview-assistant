"""Talent pool MCP server for candidate pool query and statistics."""

import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from mcp_servers import MCPServer
from db import get_db, init_db


class TalentServer(MCPServer):
    def __init__(self):
        super().__init__('talent-pool', '1.0.0')
        init_db()

    def _list_tools(self):
        return [
            {
                'name': 'query_talent_pool_stats',
                'description': 'Query talent pool statistics: total candidates, average score, and distribution by source.',
                'inputSchema': {'type': 'object', 'properties': {}, 'required': []}
            },
            {
                'name': 'search_talent_pool',
                'description': 'Search the candidate pool by position or keyword, ranked by total score.',
                'inputSchema': {
                    'type': 'object',
                    'properties': {
                        'query': {'type': 'string', 'description': 'Position name or candidate keyword'}
                    },
                    'required': ['query']
                }
            },
        ]

    async def _call_tool(self, name: str, arguments: dict) -> str:
        if name == 'query_talent_pool_stats':
            return self._stats()
        if name == 'search_talent_pool':
            return self._search(arguments.get('query', ''))
        return f'Unknown tool: {name}'

    def _stats(self) -> str:
        try:
            conn = get_db()
            total = conn.execute('SELECT COUNT(*) AS c FROM candidates').fetchone()['c']
            avg = conn.execute('SELECT AVG(total_score) AS a FROM candidates').fetchone()['a']
            by_source = conn.execute(
                'SELECT source, COUNT(*) AS c, AVG(total_score) AS a FROM candidates GROUP BY source'
            ).fetchall()
            conn.close()
            lines = [f'Talent pool total: {total} candidates', f'Average score: {round(avg or 0, 2)}/10']
            for row in by_source:
                lines.append(f'  {row["source"]}: {row["c"]} candidates, avg {round(row["a"] or 0, 2)}')
            return '\n'.join(lines)
        except Exception as exc:
            return f'Failed to query talent pool stats: {str(exc)}'

    def _search(self, query: str) -> str:
        if not query:
            return 'Please provide a search query.'
        try:
            conn = get_db()
            like = f'%{query}%'
            rows = conn.execute(
                '''SELECT name, position, resume, total_score, source FROM candidates
                   WHERE position LIKE ? OR name LIKE ? OR resume LIKE ?
                   ORDER BY total_score DESC LIMIT 5''',
                (like, like, like)
            ).fetchall()
            conn.close()
            if not rows:
                return f'No candidates found for: {query}'
            lines = [f'Found {len(rows)} candidates for: {query}']
            for i, row in enumerate(rows):
                lines.append(f"\n[{i + 1}] {row['name']} | {row['position']} | 得分 {row['total_score']}/10 | {row['source']}")
                lines.append(f"    简历摘要：{(row['resume'] or '')[:120]}")
            return '\n'.join(lines)
        except Exception as exc:
            return f'Failed to search talent pool: {str(exc)}'


if __name__ == '__main__':
    server = TalentServer()
    asyncio.run(server.run())
