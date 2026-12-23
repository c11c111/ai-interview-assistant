import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

# 必须在导入 huggingface_hub / sentence_transformers 前设置，否则端点会被缓存为 huggingface.co。
HF_ENDPOINT = os.getenv('HF_ENDPOINT', 'https://hf-mirror.com')
os.environ.setdefault('HF_ENDPOINT', HF_ENDPOINT)
os.environ.setdefault('HF_HUB_DOWNLOAD_TIMEOUT', '20')

DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY', 'your-api-key-here')
DEEPSEEK_BASE_URL = os.getenv('DEEPSEEK_BASE_URL', 'https://api.deepseek.com')
DEEPSEEK_MODEL = os.getenv('DEEPSEEK_MODEL', 'deepseek-chat')

FLASK_HOST = os.getenv('FLASK_HOST', '0.0.0.0')
FLASK_PORT = int(os.getenv('FLASK_PORT', 5000))
FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'true').lower() == 'true'
SECRET_KEY = os.getenv('SECRET_KEY', 'ai-interview-secret')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Embedding：优先 OpenAI 兼容 Embedding API，未配置 API Key 时自动降级为本地模型。
EMBEDDING_PROVIDER = os.getenv('EMBEDDING_PROVIDER', 'local')  # local / openai_compatible
EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'shibing624/text2vec-base-chinese')
EMBEDDING_API_KEY = os.getenv('EMBEDDING_API_KEY', '')
EMBEDDING_BASE_URL = os.getenv('EMBEDDING_BASE_URL', '')

VECTOR_STORE_PATH = os.path.join(os.path.dirname(__file__), 'data', 'chroma_db')
VECTOR_COLLECTION = os.getenv('VECTOR_COLLECTION', 'cs_notes_kb')
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'data', 'uploads')

# 面试知识库 markdown 源目录（CS-Notes 题库）
NOTES_DIR = os.path.join(os.path.dirname(__file__), 'knowledge', 'CS-Notes-master', 'notes')

AGENT_TEMPERATURE = 0.7
MAX_QUESTIONS = 8

# Redis 会话持久化；未配置或不可用时自动降级为 JSON 文件存储。
REDIS_URL = os.getenv('REDIS_URL', 'redis://127.0.0.1:6379/0')
INTERVIEW_SESSION_TTL = int(os.getenv('INTERVIEW_SESSION_TTL', '86400'))
INTERVIEW_SESSION_FILE = os.path.join(BASE_DIR, 'data', 'interview_sessions.json')

# 四维评分权重，用于系统侧计算加权总分（四者之和应为 1.0）。
EVAL_WEIGHTS = {
    'technical_accuracy': 0.35,
    'communication': 0.20,
    'depth_breadth': 0.25,
    'problem_solving': 0.20,
}
