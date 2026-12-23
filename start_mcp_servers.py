"""MCP Server Launcher - starts interview assistant MCP servers."""

import os
import subprocess
import sys


SERVERS = [
    ('RAG Knowledge', [sys.executable, '-u', '-m', 'mcp_servers.rag_server']),
    ('Talent Pool', [sys.executable, '-u', '-m', 'mcp_servers.talent_server']),
    ('Web Search', [sys.executable, '-u', '-m', 'mcp_servers.web_search_server']),
]


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    env = os.environ.copy()
    env['PYTHONUNBUFFERED'] = '1'

    processes = []
    print('=' * 55)
    print('  AI Mock Interview Assistant - MCP Servers')
    print('=' * 55)

    for name, command in SERVERS:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        processes.append((name, process))
        print(f'  [{name}] PID {process.pid} started')

    print('=' * 55)
    print('  All MCP servers running. Press Ctrl+C to stop.')
    print('=' * 55)

    try:
        for _, process in processes:
            process.wait()
    except KeyboardInterrupt:
        print('\nShutting down...')
        for _, process in processes:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        print('All servers stopped.')


if __name__ == '__main__':
    main()
