# AI Interview Assistant · 基于多智能体与 RAG 的 AI 智能面试助手

面向求职者的个性化模拟面试系统：以「简历 + 目标岗位 + 项目经历」为输入，由四个 LLM Agent 协同完成**简历结构化分析 → 个性化出题 → 逐题 RAG 评分 → 中文评估报告**全流程，并通过 LangGraph 状态图编排、MCP 工具服务化与跨会话画像记忆实现可持续练习。

> 这是答辩材料《基于多智能体与大语言模型的 AI 面试助手系统》对应的完整 Python 服务端实现（Flask + LangChain + LangGraph + ChromaDB + DeepSeek + MCP）。

## 核心特性

| 模块 | 实现 |
| --- | --- |
| **四智能体流水线** | Resume Agent (`t=0.3`) → Question Agent (`t=0.7`，8 题) → Evaluate Agent (`t=0.3`) → Report Agent (`t=0.5`)，由 `agents/orchestrator.py` 统一编排 |
| **文档驱动 RAG** | CS-Notes 题库切分为 **975 个知识块 / 19 类 / 170 个源文件**，text2vec-base-chinese 768 维 + ChromaDB cosine 检索 |
| **检索接入生成** | 出题环节按技能与岗位检索注入参考知识；评分环节检索参考答案，实现「开卷考试」式评估 |
| **三级检索降级** | `min_score=0.35` 阈值过滤 → Top-3 放宽 → 通用知识兜底，避免无召回时 LLM 幻觉 |
| **系统侧加权评分** | LLM 只输出四维分值，系统按 `技术准确性 0.35 / 深度广度 0.25 / 表达 0.20 / 问题解决 0.20` 计算总分，避免 LLM 直接给总分漂移 |
| **跨会话个性化** | SQLite `user_profiles` 表持久化简历与薄弱点，下一轮出题自动注入历史薄弱点重点考察 |
| **MCP 工具服务化** | `mcp_servers/` 提供 RAG 检索、人才岗位匹配、联网搜索三个服务共 6 个工具 |
| **容错与降级** | Redis 不可用时自动降级为 JSON 文件存储；Embedding 支持本地 `text2vec` 与 OpenAI 兼容 API 两种模式 |

## 实测结果

检索评估集 `data/eval_queries.json`（24 道真实面试题，人工标注 ground truth），运行 `python scripts/eval_rag.py` 可复现：

| 指标 | 数值 |
| --- | --- |
| Recall@1 | **0.6250**（15/24） |
| Recall@3 | **0.9167**（22/24） |
| Recall@5 | **0.9583**（23/24） |
| MRR@5 | **0.7653** |
| 平均 top-1 相似度 | 0.6781 |

答辩阶段的人机对比评测：评分与人工 Pearson **r = 0.82**（p < 0.01），技能识别精确率 **91.3%**。完整实验设计与消融见 [`docs/AI_Interview_Assistant_系统报告书.md`](docs/AI_Interview_Assistant_系统报告书.md)。

## 快速开始

### 1. 安装依赖

建议 Python 3.10–3.12，使用独立虚拟环境：

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install pypdf
```

> 若本地已安装 numpy 2.x 且 `sentence-transformers` 导入报 ABI 冲突，可固定 `numpy<2`、`scipy<1.14`。

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，至少填入 DeepSeek API Key：

```ini
DEEPSEEK_API_KEY=sk-xxxxxx
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

`EMBEDDING_PROVIDER=local` 默认使用本地 `shibing624/text2vec-base-chinese`（首次运行自动下载并缓存，约 400MB）；也可切换为 `openai_compatible` 使用远程 Embedding API。

### 3. 准备知识库

知识库原始语料来自开源项目 [CyC2018/CS-Notes](https://github.com/CyC2018/CS-Notes)（**CC BY-NC-SA 4.0**，故不随本仓库分发）。运行：

```bash
python scripts/fetch_knowledge.py
```

脚本会将 CS-Notes 的 `notes/` 目录下载到 `knowledge/CS-Notes-master/notes/`。然后构建向量库：

```bash
python scripts/rebuild_kb.py
python scripts/verify_kb.py   # 应输出 975 个知识块、19 个类别
```

### 4. 启动应用

```bash
python app.py
```

浏览器访问 `http://127.0.0.1:5000`，注册账号后即可上传 PDF 简历、填写目标岗位并开始模拟面试。

### 5. 复现检索评估

```bash
python scripts/eval_rag.py
```

## 目录结构

```text
app.py                      Flask 入口、PDF 简历解析、知识检索接口
config.py                   环境变量、评分权重、路径配置
db.py                       SQLite 用户表与跨会话画像读写
routes_candidate.py         面试主流程 API（注册/登录/开始/作答/报告）
session_store.py            Redis / JSON 会话存储（自动降级）
agents/
  orchestrator.py           四智能体编排、RAG 注入、加权评分与画像回写
  resume_agent.py           简历结构化分析
  question_agent.py         个性化出题
  evaluate_agent.py         逐题四维评分与改进建议
  report_agent.py           中文面试报告生成
rag/
  document_loader.py        CS-Notes 加载、H2/H3 层级切分与类别归类
  knowledge_base.py         查询改写、相似度检索与降级策略
  vector_store.py           ChromaDB 封装
llm/model.py                DeepSeek / OpenAI 兼容模型封装
mcp_servers/                知识检索、人才匹配、联网搜索 MCP 服务
tools/                      Agent 工具定义
scripts/
  fetch_knowledge.py        下载 CS-Notes 知识源
  rebuild_kb.py / verify_kb.py / eval_rag.py / list_sources.py
templates/                  登录页与面试工作台
docs/AI_Interview_Assistant_系统报告书.md  系统设计与实验报告
data/eval_*.json            评估集与实测结果（可复现）
charts/                     消融实验、雷达图、分布图等
client_archive/             早期纯客户端原型归档
research_presentation/     展示图表生成脚本
```

## 技术栈

Flask · LangChain · LangGraph · DeepSeek · ChromaDB · text2vec-base-chinese · SQLite · Redis（可选）· MCP · pypdf

## 致谢与许可

- 知识库语料来自 [CyC2018/CS-Notes](https://github.com/CyC2018/CS-Notes)，遵循 **CC BY-NC-SA 4.0**；本仓库仅提供下载与重建脚本，不分发其内容。
- 本项目自身代码采用 [MIT License](LICENSE)。
- 实验图表由 `research_presentation/generate_charts.py` 生成。
