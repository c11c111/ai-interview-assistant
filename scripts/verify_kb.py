"""知识库检索效果验证。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from rag.knowledge_base import kb
from rag.vector_store import vector_store

kb.initialize()
print('collection count:', kb.get_count())
print('categories:', len(kb.get_categories()))

queries = ['TCP三次握手', '数据库索引 B+树', '单例模式', '进程和线程的区别', '反转链表']
for q in queries:
    print('=' * 60)
    print('QUERY:', q)
    hits = kb.search(q, top_k=2)
    for h in hits:
        m = h['metadata']
        cat = m.get('category', '')
        title = m.get('title', '')
        sec = m.get('section', '')
        print(f"  [{cat}] {title} / {sec}  score={h['score']}")
        print('    ', h['content'][:90].replace('\n', ' '))

# 确认旧集合已清理
try:
    from chromadb.config import Settings
    import chromadb, config
    client = chromadb.PersistentClient(path=config.VECTOR_STORE_PATH, settings=Settings(anonymized_telemetry=False))
    print('existing collections:', client.list_collections())
except Exception as e:
    print('list collections err:', e)
