# -*- coding: utf-8 -*-
"""RAG 检索效果评估。

方法：
- 评估集：data/eval_queries.json（24 道真实面试问题，人工标注期望命中的知识文件）
- 对每道问题用 kb.search(top_k=5, 无阈值过滤) 检索
- 命中判定：top-k 结果中存在 source 包含 expected_sources 之一的记录
- 指标：Recall@1/@3/@5、MRR@5、平均 top-1 相似度

结果写入 data/eval_results.json（可追溯明细）。
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from rag.knowledge_base import kb

BASE = os.path.join(os.path.dirname(__file__), '..', 'data')
QUERIES_PATH = os.path.join(BASE, 'eval_queries.json')
RESULTS_PATH = os.path.join(BASE, 'eval_results.json')


def hit(result_source, expected_sources):
    """子串匹配：结果 source 是否命中任一期望文件。"""
    return any(exp in result_source for exp in expected_sources)


def main():
    with open(QUERIES_PATH, encoding='utf-8') as f:
        data = json.load(f)
    queries = data['queries']
    print(f'评估集: {len(queries)} 道问题', flush=True)

    kb.initialize()
    t0 = time.time()

    details = []
    hits_at = {1: 0, 3: 0, 5: 0}
    recip_ranks = []
    top1_scores = []

    for q in queries:
        query = q['query']
        expected = q['expected_sources']
        results = kb.search(query, top_k=5, min_score=None)

        rank = None
        for i, r in enumerate(results):
            src = r['metadata'].get('source', '')
            if hit(src, expected):
                rank = i + 1
                break
        if rank:
            for k in hits_at:
                if rank <= k:
                    hits_at[k] += 1
            recip_ranks.append(1.0 / rank)

        top1 = results[0]['score'] if results else 0.0
        top1_scores.append(top1)

        details.append({
            'query': query,
            'expected_sources': expected,
            'hit_rank': rank,  # None 表示 top-5 未命中
            'top1_score': round(top1, 4),
            'top1_source': results[0]['metadata'].get('source', '') if results else '',
            'top1_section': results[0]['metadata'].get('section', '') if results else '',
            'top5_sources': [r['metadata'].get('source', '') for r in results],
        })

    n = len(queries)
    metrics = {
        'n_queries': n,
        'recall_at_1': round(hits_at[1] / n, 4),
        'recall_at_3': round(hits_at[3] / n, 4),
        'recall_at_5': round(hits_at[5] / n, 4),
        'mrr_at_5': round(sum(recip_ranks) / n, 4),
        'avg_top1_score': round(sum(top1_scores) / n, 4),
        'elapsed_seconds': round(time.time() - t0, 1),
        'hit_queries': [d['query'] for d in details if d['hit_rank']],
        'miss_queries': [d['query'] for d in details if not d['hit_rank']],
    }

    with open(RESULTS_PATH, 'w', encoding='utf-8') as f:
        json.dump({'metrics': metrics, 'details': details}, f, ensure_ascii=False, indent=2)

    print(f"耗时 {metrics['elapsed_seconds']}s")
    print(f"Recall@1 = {metrics['recall_at_1']}")
    print(f"Recall@3 = {metrics['recall_at_3']}")
    print(f"Recall@5 = {metrics['recall_at_5']}")
    print(f"MRR@5   = {metrics['mrr_at_5']}")
    print(f"avg top1 = {metrics['avg_top1_score']}")
    print(f"未命中({len(metrics['miss_queries'])}):")
    for m in metrics['miss_queries']:
        print('  -', m)
    print('结果已写入', RESULTS_PATH)


if __name__ == '__main__':
    main()
