import os
import chromadb
from chromadb.config import Settings
import config


class ChromaVectorStore:
    def __init__(self, collection_name=None):
        collection_name = collection_name or config.VECTOR_COLLECTION
        os.makedirs(config.VECTOR_STORE_PATH, exist_ok=True)
        self.client = chromadb.PersistentClient(
            path=config.VECTOR_STORE_PATH,
            settings=Settings(anonymized_telemetry=False)
        )
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )

    def add_documents(self, docs, embeddings, force=False):
        """写入文档（幂等 upsert）。集合非空且未强制时跳过。"""
        if not force and self.collection.count() > 0:
            return self.collection.count()
        texts = [d["content"] for d in docs]
        metadatas = [{
            "category": d.get("category", ""),
            "source": d.get("source", ""),
            "title": d.get("title", ""),
            "section": d.get("section", ""),
        } for d in docs]
        ids = [f"{_safe_id(d.get('source', 'doc'))}_{i}" for i, d in enumerate(docs)]
        vectors = embeddings.embed_documents(texts)
        # upsert 保证同一 id 重复写入不会产生重复文档
        self.collection.upsert(
            documents=texts,
            metadatas=metadatas,
            embeddings=vectors,
            ids=ids
        )
        return len(docs)

    def search(self, query, embeddings, top_k=5, filter_category=None, min_score=None):
        query_vec = embeddings.embed_query(query)
        where = {"category": filter_category} if filter_category else None
        results = self.collection.query(
            query_embeddings=[query_vec],
            n_results=top_k,
            where=where
        )
        docs = []
        if results.get("documents") and results["documents"][0]:
            distances = results.get("distances") or [[]]
            metadatas = results.get("metadatas") or [[]]
            for i, doc in enumerate(results["documents"][0]):
                dist = distances[0][i] if distances[0] else 0
                score = round(1 - dist, 4)  # cosine 距离 -> 相似度
                if min_score is not None and score < min_score:
                    continue
                docs.append({
                    "content": doc,
                    "metadata": metadatas[0][i] if metadatas[0] else {},
                    "score": score
                })
        return docs

    def get_count(self):
        return self.collection.count()

    def reset(self):
        """清空并重建集合（用于知识数据变更后强制刷新）。"""
        name = self.collection.name
        self.client.delete_collection(name)
        self.collection = self.client.get_or_create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"}
        )

    def delete_collection(self, name):
        """删除指定集合（用于清理旧知识库）。"""
        try:
            self.client.delete_collection(name)
        except Exception:
            pass


def _safe_id(source):
    import re
    return re.sub(r'[^A-Za-z0-9_\-]+', '_', source or 'doc').strip('_')


vector_store = ChromaVectorStore()