import re
import sys

import config
from .document_loader import load_cs_notes_docs
from .vector_store import vector_store
from llm.model import get_embeddings


# 检索 query 精炼：去掉常见疑问前缀词，保留核心考察点，提升召回相关性。
_QUERY_PREFIXES = [
    '请解释一下', '请解释', '请描述一下', '请描述', '请说明一下', '请说明',
    '请谈谈', '请讲一讲', '请介绍一下', '介绍一下', '什么是', '何为',
    '如何', '为什么', '阐述一下', '说说', '讲讲',
]


def refine_query(query, max_len=80):
    """对检索 query 做轻量清洗：去除疑问前缀、压缩空白、截断。"""
    q = (query or '').strip()
    for p in _QUERY_PREFIXES:
        if q.startswith(p):
            q = q[len(p):].strip()
            break
    q = re.sub(r'\s+', ' ', q)
    return q[:max_len]


class InterviewKnowledgeBase:
    """面试知识库：从 CS-Notes 题库 markdown 文件加载、切分、嵌入并检索。"""

    def __init__(self):
        self.docs = []
        self._initialized = False

    def initialize(self, force=False):
        """初始化向量库。force=True 时清空重建（知识文件更新后使用）。"""
        if force:
            vector_store.reset()
            self._initialized = False

        # 解析 markdown 文件很轻量，每次都做以保持类别列表最新
        self.docs = load_cs_notes_docs(config.NOTES_DIR)

        # 集合为空时才嵌入写入，避免每次启动重复嵌入
        if vector_store.get_count() == 0:
            embeddings = get_embeddings()
            count = vector_store.add_documents(self.docs, embeddings)
            sys.stderr.write(f'[KB] Vector store initialized with {count} chunks\n')
            sys.stderr.flush()

        self._initialized = True

    def search(self, query, top_k=5, category=None, min_score=None, refine=True):
        embeddings = get_embeddings()
        q = refine_query(query) if refine else (query or '')
        return vector_store.search(
            q,
            embeddings,
            top_k=top_k,
            filter_category=category,
            min_score=min_score,
        )

    def get_categories(self):
        return sorted(set(d['category'] for d in self.docs))

    def get_count(self):
        return vector_store.get_count()


kb = InterviewKnowledgeBase()
