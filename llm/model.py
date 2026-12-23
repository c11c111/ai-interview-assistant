import config
import os

os.environ.setdefault('HF_ENDPOINT', config.HF_ENDPOINT)
os.environ.setdefault('HF_HUB_DOWNLOAD_TIMEOUT', '20')
# 本地嵌入模型已缓存，强制离线加载，避免每次启动/首次检索都卡在 HF Hub 握手重试
os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ.setdefault('TRANSFORMERS_OFFLINE', '1')

from langchain_openai import ChatOpenAI


def get_llm(temperature=None):
    return ChatOpenAI(
        model=config.DEEPSEEK_MODEL,
        api_key=config.DEEPSEEK_API_KEY,
        base_url=config.DEEPSEEK_BASE_URL,
        temperature=temperature or config.AGENT_TEMPERATURE,
        max_tokens=2048,
    )


class SemanticEmbeddings:
    """统一 Embedding 入口。

    优先使用 OpenAI 兼容 Embedding API；未配置 API Key 时，
    自动降级为本地 SentenceTransformer，避免 RAG 初始化失败。
    """

    def __init__(self):
        self.backend = self._build_backend()
        self._dimension = None

    def _build_backend(self):
        provider = (config.EMBEDDING_PROVIDER or '').strip().lower()
        use_api = provider in ('openai_compatible', 'openai', 'api')
        if use_api and config.EMBEDDING_API_KEY:
            from langchain_openai import OpenAIEmbeddings
            return OpenAIEmbeddings(
                model=config.EMBEDDING_MODEL,
                api_key=config.EMBEDDING_API_KEY,
                base_url=config.EMBEDDING_BASE_URL or None,
                chunk_size=16,
            )

        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(config.EMBEDDING_MODEL, device='cpu')

    def embed_documents(self, texts):
        texts = [(text or '') for text in texts]
        if hasattr(self.backend, 'embed_documents'):
            vectors = self.backend.embed_documents(texts)
            return [[float(x) for x in vec] for vec in vectors]

        vectors = self.backend.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return vectors.tolist()

    def embed_query(self, text):
        if hasattr(self.backend, 'embed_query'):
            return [float(x) for x in self.backend.embed_query(text or '')]

        vector = self.backend.encode(
            text or '',
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return vector.tolist()

    @property
    def dimension(self):
        if self._dimension is None:
            self._dimension = len(self.embed_query('dimension probe'))
        return self._dimension


_embeddings_instance = None


def get_embeddings():
    global _embeddings_instance
    if _embeddings_instance is None:
        _embeddings_instance = SemanticEmbeddings()
    return _embeddings_instance
