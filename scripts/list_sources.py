# -*- coding: utf-8 -*-
"""列出知识库所有 source 文件名 + 类别分布，供设计评估集使用。"""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from collections import Counter, defaultdict
from rag.document_loader import load_cs_notes_docs
import config

docs = load_cs_notes_docs(config.NOTES_DIR)

# 按 source 分组，列出每类的文件
by_cat = defaultdict(set)
for d in docs:
    by_cat[d['category']].add(d['source'])

out = []
out.append(f"总知识块: {len(docs)}")
out.append(f"总文件数: {len(set(d['source'] for d in docs))}")
out.append("")
cat_count = Counter(d['category'] for d in docs)
for cat, cnt in sorted(cat_count.items(), key=lambda x: -x[1]):
    files = sorted(by_cat[cat])
    out.append(f"### {cat} ({cnt} 块, {len(files)} 文件)")
    for f in files:
        out.append(f"  - {f}")

# 也列出几个关键文件下的 section 名，确认 ground truth 用
out.append("")
out.append("### 关键文件 section 抽样（用于评估集 ground truth）")
for src in ['计算机网络 - 传输层.md', 'MySQL.md', '计算机操作系统 - 进程管理.md',
            '设计模式.md', 'Redis.md', 'Java 容器.md']:
    secs = [d['section'] for d in docs if d['source'] == src]
    out.append(f"{src}: {len(secs)} 块")
    for s in secs[:12]:
        out.append(f"    - {s}")

result = "\n".join(out)
path = os.path.join(os.path.dirname(__file__), '..', 'data', 'sources_dump.txt')
with open(path, 'w', encoding='utf-8') as f:
    f.write(result)
print("written", path)
