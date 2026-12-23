// ============================================================
// knowledge.js — 客户端知识检索
// 原服务端方案：SentenceTransformer(text2vec-base-chinese) 生成
// 768 维向量 + ChromaDB 余弦检索。纯客户端无法运行 Python 模型，
// 这里用「中文 n-gram + TF-IDF 加权」近似实现同样的语义检索，
// 检索对象仍是原有 23 条面试知识数据（client/js/data.js）。
// ============================================================
(function (global) {
  'use strict';

  var KB = global.INTERVIEW_KNOWLEDGE || [];

  // 去标点、转小写，仅保留中英文与数字
  function normalize(text) {
    return String(text || '')
      .toLowerCase()
      .replace(/[^\u4e00-\u9fa5a-z0-9]/g, ' ');
  }

  // 提取中文 2-4 字 n-gram 与英文/数字词
  function tokenize(text) {
    var tokens = {};
    var norm = normalize(text);
    var cjk = norm.replace(/[a-z0-9]+/g, ' ');
    var cjkChars = cjk.replace(/\s+/g, '');
    for (var n = 2; n <= 4; n++) {
      for (var i = 0; i + n <= cjkChars.length; i++) {
        var gram = cjkChars.substr(i, n);
        tokens[gram] = (tokens[gram] || 0) + 1;
      }
    }
    var words = norm.split(/\s+/);
    for (var j = 0; j < words.length; j++) {
      if (/^[a-z0-9]{2,}$/.test(words[j])) {
        tokens[words[j]] = (tokens[words[j]] || 0) + 1;
      }
    }
    return tokens;
  }

  function buildIndex() {
    var index = [];
    for (var d = 0; d < KB.length; d++) {
      index.push({ doc: KB[d], tokens: tokenize(KB[d].content) });
    }
    return index;
  }

  var _index = null;
  function getIndex() {
    if (!_index) _index = buildIndex();
    return _index;
  }

  function idf(term, totalDocs) {
    var containing = 0;
    var index = getIndex();
    for (var i = 0; i < index.length; i++) {
      if (index[i].tokens[term]) containing++;
    }
    return Math.log((totalDocs + 1) / (containing + 1)) + 1;
  }

  // 检索：query 与每篇文档按 n-gram 重合度打分（TF-IDF 风格）
  function search(query, topK, category) {
    var qTokens = tokenize(query || '');
    var index = getIndex();
    var totalDocs = index.length;
    var scored = [];

    for (var i = 0; i < index.length; i++) {
      if (category && index[i].doc.category !== category) continue;
      var entry = index[i];
      var score = 0;
      var matched = 0;
      for (var term in qTokens) {
        var w = entry.tokens[term] || 0;
        if (w > 0) {
          score += (1 + Math.log(w)) * idf(term, totalDocs) * Math.min(qTokens[term], 3);
          matched++;
        }
      }
      // 长度归一化，避免长文档占优
      var docLen = 0;
      for (var t in entry.tokens) docLen += entry.tokens[t];
      if (docLen > 0) score = score / Math.sqrt(docLen);
      if (matched > 0) {
        scored.push({
          content: entry.doc.content,
          category: entry.doc.category,
          score: Math.round(score * 1000) / 1000
        });
      }
    }

    scored.sort(function (a, b) { return b.score - a.score; });
    return scored.slice(0, topK || 5);
  }

  function getCategories() {
    var seen = [];
    for (var i = 0; i < KB.length; i++) {
      if (seen.indexOf(KB[i].category) === -1) seen.push(KB[i].category);
    }
    return seen.sort();
  }

  function getCount() {
    return KB.length;
  }

  global.KnowledgeBase = {
    search: search,
    getCategories: getCategories,
    getCount: getCount,
    docs: KB
  };
})(window);
