"""重建知识库向量索引。

删除旧集合，从 `knowledge/CS-Notes-master/notes/*.md` 重新切分、嵌入并写入 Chroma。
用法： python scripts/rebuild_kb.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import config
from rag.vector_store import vector_store
from rag.knowledge_base import kb

# 历史遗留的旧集合，重建时一并清理
_LEGACY_COLLECTIONS = ['interview_knowledge_v2']


def main():
    for old in _LEGACY_COLLECTIONS:
        vector_store.delete_collection(old)

    print(f"[rebuild] 目标集合: {config.VECTOR_COLLECTION}", flush=True)
    print("[rebuild] 开始切分并嵌入（首次需几分钟，取决于 CPU）...", flush=True)

    kb.initialize(force=True)

    print(f"[rebuild] 完成：共 {kb.get_count()} 个知识块", flush=True)
    print("[rebuild] 类别： " + ", ".join(kb.get_categories()), flush=True)


if __name__ == '__main__':
    main()
