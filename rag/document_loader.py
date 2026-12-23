"""从 CS-Notes 的 markdown 题库中加载并切分知识文档。

将 `knowledge/CS-Notes-master/notes/*.md` 读取为结构化知识块，供向量库摄入。
每个知识块携带 category / source / title / section 元数据，用于检索过滤与溯源。
"""
import io
import os
import re

# 目录文件名/标题 -> 知识类别 的映射规则（按优先级从高到低匹配）
_CATEGORY_RULES = [
    ('计算机网络', '计算机网络'),
    ('计算机操作系统', '操作系统'),
    ('数据库系统原理', '数据库'),
    ('MySQL', '数据库'),
    ('Redis', '数据库'),
    ('SQL', '数据库'),
    ('Java', 'Java'),
    ('设计模式', '设计模式'),
    ('剑指', '剑指Offer'),
    ('Leetcode', 'Leetcode题解'),
    ('算法', '算法'),
    ('系统设计', '系统设计'),
    ('分布式', '分布式'),
    ('消息队列', '分布式'),
    ('缓存', '分布式'),
    ('集群', '分布式'),
    ('Linux', 'Linux'),
    ('Git', 'Git'),
    ('Docker', 'Docker'),
    ('HTTP', '网络协议'),
    ('Socket', '网络协议'),
    ('正则表达式', '正则表达式'),
    ('面向对象', '面向对象'),
    ('代码可读性', '代码规范'),
    ('代码风格', '代码规范'),
    ('构建工具', '构建工具'),
    ('攻击技术', '安全'),
]

# 小文件（如剑指 Offer 单题、单个设计模式）整篇作为一个知识块；超过则按标题切分。
_MAX_FILE_CHARS = 5000
# 单个知识块的最大字符数；超过则继续下钻（h3 -> 段落）。
_MAX_CHUNK_CHARS = 1600
# 天然"单主题/单文件"的类别：一个文件就是一个知识点，不按 h2 拆散
_SINGLE_TOPIC_CATEGORIES = {'剑指Offer', '设计模式'}

# 清理 markdown 内嵌 HTML 标签（图片、div 等），保留标签内文本。
_TAG_RE = re.compile(r'</?(img|div|br|sub|sup|b|i|strong|em|code|span|a|h[1-6])[^>]*/?>', re.IGNORECASE)


def _clean_inline(text):
    """去掉 HTML 标签、HTML 注释、markdown 链接语法、多余空白。"""
    text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)  # 去掉 mathjax 等注释
    text = _TAG_RE.sub('', text)
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)  # 链接保留文字
    text = re.sub(r'[ \t]+', ' ', text)
    return text


def _strip_toc(text):
    """去掉 GFM-TOC 目录块。"""
    return re.sub(
        r'<!--\s*GFM-TOC\s*-->.*?<!--\s*GFM-TOC\s*-->', '', text, flags=re.DOTALL
    )


def _classify(name, title):
    # 数字开头的都是剑指 Offer 单题（如 "3. 数组中重复的数字" / "10.1 斐波那契数列"）
    if re.match(r'^\d+(\.\d+)*[\.\s]', name):
        return '剑指Offer'
    key = f"{name} {title}"
    for prefix, cat in _CATEGORY_RULES:
        if prefix in key:
            return cat
    return '其它'


def _extract_title(text, name):
    """取首个 h1 标题；无 h1 时退化为文件名（去掉题号前缀）。"""
    m = re.match(r'^\s*#\s+(.+?)\s*$', text, flags=re.MULTILINE)
    if m:
        return re.sub(r'^\d+(\.\d+)*\.?\s*', '', m.group(1).strip())
    base = os.path.splitext(name)[0]
    return re.sub(r'^\d+(\.\d+)*\.?\s*', '', base)


def _split_headings(text, level, fallback):
    """按指定层级标题切分，返回 [(heading, body), ...]。无该级标题时返回整块。"""
    marker = '#' * level + ' '
    lines = text.split('\n')
    sections = []
    cur_head = None
    cur = []
    for line in lines:
        if line.startswith(marker):
            if cur_head is not None or cur:
                sections.append((cur_head or fallback, '\n'.join(cur).strip()))
            cur_head = line[len(marker):].strip()
            cur = []
        else:
            cur.append(line)
    if cur_head is not None or cur:
        sections.append((cur_head or fallback, '\n'.join(cur).strip()))
    sections = [(h, b) for h, b in sections if b.strip()]
    return sections or [(fallback, text.strip())]


def _split_paras(text, max_chars):
    """按空行切分段落，聚合到不超过 max_chars 的块。"""
    paras = [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]
    chunks, cur = [], ''
    for p in paras:
        if cur and len(cur) + len(p) + 2 > max_chars:
            chunks.append(cur)
            cur = p
        else:
            cur = f"{cur}\n\n{p}".strip() if cur else p
    if cur:
        chunks.append(cur)
    return chunks or [text]


def _make_doc(heading, title, body, category, source):
    heading = (heading or title).strip()
    content = f"# {title}\n\n## {heading}\n\n{body.strip()}"
    return {
        "content": content,
        "category": category,
        "source": source,
        "title": title,
        "section": heading,
    }


def _chunk_file(text, title, category, source):
    text = _strip_toc(text)
    # 去掉首个 h1 标题行（已提取进 title）
    text = re.sub(r'^\s*#\s+[^\n]*\n?', '', text, count=1)
    text = _clean_inline(text).strip()
    if not text:
        return []

    has_h2 = bool(re.search(r'^##\s', text, flags=re.MULTILINE))
    # 单主题文件（剑指单题 / 单个设计模式），或无 h2 子主题的小文件：整篇作为一个知识块
    single_topic = (category in _SINGLE_TOPIC_CATEGORIES) or (not has_h2)
    if single_topic and len(text) <= _MAX_FILE_CHARS:
        if len(text) < 40:
            return []  # 目录/索引占位文件，无实质内容
        return [_make_doc(title, title, text, category, source)]

    # 多主题文件：h2 切分 -> 超长再 h3 -> 仍超长按段落
    docs = []
    for h2, body in _split_headings(text, 2, fallback=title):
        if len(body) < 30:
            continue
        if len(body) <= _MAX_CHUNK_CHARS:
            docs.append(_make_doc(h2, title, body, category, source))
            continue
        for h3, sub_body in _split_headings(body, 3, fallback=h2):
            if len(sub_body) < 30:
                continue
            heading = f"{h2} / {h3}" if h3 != h2 else h2
            if len(sub_body) <= _MAX_CHUNK_CHARS:
                docs.append(_make_doc(heading, title, sub_body, category, source))
            else:
                for p in _split_paras(sub_body, _MAX_CHUNK_CHARS):
                    docs.append(_make_doc(heading, title, p, category, source))
    return docs


def load_cs_notes_docs(notes_dir):
    """读取目录下所有 .md 文件并切分为知识块列表。"""
    docs = []
    if not notes_dir or not os.path.isdir(notes_dir):
        return docs
    for name in sorted(os.listdir(notes_dir)):
        if not name.endswith('.md'):
            continue
        path = os.path.join(notes_dir, name)
        try:
            with io.open(path, encoding='utf-8') as f:
                text = f.read()
        except Exception:
            continue
        title = _extract_title(text, name)
        category = _classify(name, title)
        docs.extend(_chunk_file(text, title, category, name))
    return docs
