// ============================================================
// llm.js — 浏览器端大模型调用层
// 原服务端方案：LangChain ChatOpenAI + LangGraph 多智能体编排，
// 依次调用 Resume/Question/Evaluate/Report 四个 Agent。
// 纯客户端方案：直接 fetch DeepSeek Chat API（已支持浏览器 CORS），
// 同一套提示词与输出解析逻辑在浏览器内完成。
// 未配置 API Key 时自动进入「离线演示模式」，基于知识库生成模拟输出。
// ============================================================
(function (global) {
  'use strict';

  var DEFAULT_BASE = 'https://api.deepseek.com';
  var DEFAULT_MODEL = 'deepseek-chat';

  function cfg() {
    return global.Store.getApiConfig();
  }

  function hasApiKey() {
    return !!(cfg().apiKey || '').trim();
  }

  // ---- 基础 Chat 调用 ----
  async function chat(messages, options) {
    options = options || {};
    var config = cfg();
    var resp = await fetch((config.baseUrl || DEFAULT_BASE).replace(/\/+$/, '') + '/chat/completions', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + config.apiKey.trim()
      },
      body: JSON.stringify({
        model: config.model || DEFAULT_MODEL,
        messages: messages,
        temperature: options.temperature != null ? options.temperature : 0.7,
        max_tokens: options.maxTokens || 2048,
        stream: false
      })
    });
    var data;
    try { data = await resp.json(); } catch (e) { data = {}; }
    if (!resp.ok) {
      var msg = (data && data.error && data.error.message) || ('HTTP ' + resp.status);
      throw new Error('大模型调用失败：' + msg);
    }
    var content = data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content;
    if (!content) throw new Error('大模型返回内容为空');
    return content;
  }

  function extractJson(text) {
    var m = text.match(/\{[\s\S]*\}/);
    if (m) {
      try { return JSON.parse(m[0]); } catch (e) { /* fall through */ }
    }
    return null;
  }

  // ---- 提示词（与原 agents/ 目录保持一致） ----
  var RESUME_SYSTEM_PROMPT =
    'You are a professional interviewer. Analyze the candidate resume and extract structured information.\n' +
    'Output format (JSON):\n' +
    '{"name":"candidate name or Unknown","skills":["skill1","skill2",...],"education":"education background summary",' +
    '"experience_years":"estimated years","projects":[{"name":"...","description":"...","tech_stack":[...]}],' +
    '"strengths":["..."],"weaknesses":["areas to probe in interview"],"suggested_questions":3 questions based on resume gaps}\n' +
    'Only output valid JSON. No extra text.';

  var QUESTION_SYSTEM_PROMPT =
    'You are a senior technical interviewer. Based on the candidate resume and job requirements, generate targeted interview questions.\n' +
    'Generate questions covering:\n' +
    '1. Basic Knowledge (30%): Core CS fundamentals relevant to their tech stack\n' +
    '2. Technical Depth (30%): Deep dive into their primary programming language and frameworks\n' +
    '3. Project Experience (25%): Questions about projects listed on their resume\n' +
    '4. System Design (15%): Architecture and design questions if senior enough\n' +
    'For each question provide: question text, question type (basic/technical/project/design), expected answer key points, difficulty (easy/medium/hard).\n' +
    'Output as numbered list in Chinese. Be specific - mention actual technologies from their resume.';

  var EVALUATE_SYSTEM_PROMPT =
    'You are a professional interview evaluator. Evaluate the candidate answer against a reference standard.\n' +
    'Scoring dimensions (each 1-10): accuracy, completeness, depth, structure, communication.\n' +
    'Output format (JSON):\n' +
    '{"scores":{"accuracy":N,"completeness":N,"depth":N,"structure":N,"communication":N},' +
    '"total_score":N(average of 5),"strengths":[...],"improvements":[...],' +
    '"model_answer":"a concise reference answer","follow_up_suggestion":"suggested follow-up question"}\n' +
    'Only output valid JSON. No extra text.';

  var REPORT_SYSTEM_PROMPT =
    'You are a professional interview report writer. Generate a comprehensive interview evaluation report.\n' +
    'The report should include:\n' +
    '1. Overall Assessment (score + summary paragraph)\n' +
    '2. Detailed Scores by Dimension (table format)\n' +
    '3. Knowledge Strengths (specific areas)\n' +
    '4. Areas for Improvement (actionable advice)\n' +
    '5. Recommended Study Plan (specific resources and timeline)\n' +
    '6. Hiring Recommendation (strong hire / hire / borderline / not recommended)\n' +
    'Use professional but encouraging tone. Output in Chinese. Use Markdown formatting.';

  // ---- Agent 1：简历分析 ----
  async function analyzeResume(resumeText) {
    if (!hasApiKey()) return offlineAnalyzeResume(resumeText);
    var content = await chat([
      { role: 'system', content: RESUME_SYSTEM_PROMPT },
      { role: 'user', content: 'Resume content:\n' + String(resumeText || '').slice(0, 6000) }
    ], { temperature: 0.3, maxTokens: 1024 });
    var parsed = extractJson(content);
    return parsed ? { raw: content, data: parsed } : { raw: content, data: null };
  }

  // ---- Agent 2：生成面试题 ----
  async function generateQuestions(resumeAnalysisRaw, jobDescription, numQuestions) {
    if (!hasApiKey()) return offlineGenerateQuestions();
    var content = await chat([
      { role: 'system', content: QUESTION_SYSTEM_PROMPT },
      {
        role: 'user',
        content: 'Candidate Resume Analysis:\n' + String(resumeAnalysisRaw || '').slice(0, 3000) +
          '\n\nJob Description (if provided):\n' + String(jobDescription || '通用岗位') +
          '\n\nGenerate ' + numQuestions + ' interview questions. Output in Chinese.'
      }
    ], { temperature: 0.7, maxTokens: 2048 });
    return parseQuestions(content);
  }

  function parseQuestions(text) {
    var lines = String(text || '').trim().split('\n');
    var questions = [];
    var current = null;
    var prefixes = ['1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.', '10.'];
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i].trim();
      if (!line) continue;
      var isNew = false;
      for (var p = 0; p < prefixes.length; p++) {
        if (line.indexOf(prefixes[p]) === 0 && (line.indexOf(' ') < 6 || line.length < 10 || line.indexOf('**') >= 0 && line.indexOf('**') < 20)) {
          isNew = true;
          break;
        }
      }
      if (isNew) {
        if (current) questions.push(current);
        current = { text: line, type: 'general', difficulty: 'medium', key_points: '' };
      } else if (current) {
        current.key_points += line + ' ';
      }
    }
    if (current) questions.push(current);
    return questions.length ? questions : [{ text: '请做自我介绍', type: 'general', difficulty: 'easy', key_points: '' }];
  }

  // ---- Agent 3：答案评估（含知识库检索参考） ----
  async function evaluateAnswer(question, answer, techStack, referenceKnowledge) {
    if (!hasApiKey()) return offlineEvaluateAnswer(question, answer, referenceKnowledge);
    var content = await chat([
      { role: 'system', content: EVALUATE_SYSTEM_PROMPT },
      {
        role: 'user',
        content: 'Interview Question:\n' + question +
          '\n\nReference Knowledge (from knowledge base):\n' + String(referenceKnowledge || '').slice(0, 4000) +
          '\n\nCandidate Answer:\n' + String(answer || '').slice(0, 4000) +
          '\n\nCandidate Tech Stack: ' + techStack +
          '\n\nEvaluate the answer by comparing it with the reference knowledge. Output in Chinese with JSON scores.'
      }
    ], { temperature: 0.3, maxTokens: 1024 });
    var parsed = extractJson(content);
    return parsed || { raw: content, scores: {}, total_score: null, strengths: [], improvements: [], model_answer: '', follow_up_suggestion: '' };
  }

  // ---- Agent 4：报告生成 ----
  async function generateReport(resumeAnalysisRaw, evaluationSummary) {
    if (!hasApiKey()) return offlineGenerateReport(evaluationSummary);
    var content = await chat([
      { role: 'system', content: REPORT_SYSTEM_PROMPT },
      {
        role: 'user',
        content: 'Candidate Info:\n' + String(resumeAnalysisRaw || '').slice(0, 3000) +
          '\n\nInterview Results:\n' + String(evaluationSummary || '') +
          '\n\nGenerate a final interview evaluation report in Chinese with Markdown formatting.'
      }
    ], { temperature: 0.5, maxTokens: 2048 });
    return content;
  }

  // ---- 离线演示模式（无 API Key 时可用） ----
  var TECH_KEYWORDS = ['python', 'java', 'javascript', 'js', 'c++', 'c#', 'go', 'golang', 'sql', 'mysql', 'redis', 'flask', 'django', 'spring', 'react', 'vue', 'docker', 'k8s', 'kubernetes', 'git', 'linux', '机器学习', '深度学习', 'nlp', '大模型', '数据分析'];

  function offlineAnalyzeResume(resumeText) {
    var text = String(resumeText || '').toLowerCase();
    var skills = TECH_KEYWORDS.filter(function (k) {
      var kw = k.toLowerCase();
      if (/^[a-z0-9+#]+$/.test(kw)) {
        return new RegExp('(^|[^a-z0-9])' + kw.replace(/[.+]/g, function (m) { return '\\' + m; }) + '([^a-z0-9]|$)').test(text);
      }
      return text.indexOf(kw) !== -1;
    });
    var data = {
      name: 'Unknown',
      skills: skills.length ? skills : ['通用软件技术'],
      education: '根据简历内容判断',
      experience_years: '未知',
      projects: [],
      strengths: skills.length ? ['具备 ' + skills.slice(0, 3).join('、') + ' 相关经验'] : ['具备基础技术能力'],
      weaknesses: ['缺少项目细节，建议补充量化结果', '面试表达可进一步结构化'],
      suggested_questions: ['请介绍你最有代表性的项目', '你如何解决项目中的技术难题？', '你未来的职业规划是什么？']
    };
    return { raw: JSON.stringify(data), data: data };
  }

  function offlineGenerateQuestions() {
    var questions = [];
    var pick = ['请做一下自我介绍。', '请介绍你最有代表性的一个项目，包括你的角色、难点与结果。', '请解释进程和线程的区别。', '什么是数据库索引？索引如何提高查询性能？', '请解释 RESTful API 的设计原则。', '请描述一次你解决过的技术难题，并说明你的解决思路。', '如何设计一个短链接系统？', 'Python 中的 GIL 是什么？它对多线程有什么影响？'];
    for (var i = 0; i < pick.length; i++) {
      questions.push({ text: pick[i], type: i % 4 === 0 ? 'basic' : i % 4 === 1 ? 'project' : i % 4 === 2 ? 'technical' : 'design', difficulty: i < 2 ? 'easy' : i < 5 ? 'medium' : 'hard', key_points: '' });
    }
    return questions;
  }

  function offlineEvaluateAnswer(question, answer, referenceKnowledge) {
    var aLen = String(answer || '').length;
    var refLen = String(referenceKnowledge || '').length;
    var base = aLen < 20 ? 3 : aLen < 80 ? 5 : aLen < 200 ? 7 : 8.5;
    var scores = {
      accuracy: Math.min(10, Math.round((base + 0.3) * 10) / 10),
      completeness: Math.min(10, Math.round((base + (refLen > 50 ? 0.5 : 0)) * 10) / 10),
      depth: Math.min(10, Math.round((base - 0.3) * 10) / 10),
      structure: Math.min(10, Math.round((base + 0.2) * 10) / 10),
      communication: Math.min(10, Math.round((base + 0.4) * 10) / 10)
    };
    var total = Math.round((scores.accuracy + scores.completeness + scores.depth + scores.structure + scores.communication) / 5 * 10) / 10;
    return {
      scores: scores,
      total_score: total,
      strengths: aLen > 60 ? ['回答覆盖了主要要点', '表达较为完整'] : ['回答了问题核心'],
      improvements: aLen < 60 ? ['回答偏短，建议补充原理与例子', '可结合项目场景展开'] : ['可进一步补充量化结果与边界情况'],
      model_answer: (referenceKnowledge || '').slice(0, 200),
      follow_up_suggestion: '请结合你的项目经历补充一个具体案例。'
    };
  }

  function offlineGenerateReport(evaluationSummary) {
    var lines = String(evaluationSummary || '').split('\n');
    var avg = 'N/A';
    for (var i = 0; i < lines.length; i++) {
      var m = lines[i].match(/Average Score:\s*([\d.]+)/);
      if (m) avg = m[1];
    }
    return '# 模拟面试报告\n\n## 一、总体评估\n综合得分：**' + avg + '/10**。\n\n本次模拟面试采用客户端本地离线演示模式生成，建议在设置中配置 DeepSeek API Key 后获取更精准的 AI 评估。\n\n## 二、各维度得分\n\n| 维度 | 说明 |\n| --- | --- |\n| 准确性 | 答案与参考知识的一致程度 |\n| 完整性 | 是否覆盖关键要点 |\n| 深度 | 是否体现深入理解 |\n| 结构 | 表达是否清晰有条理 |\n| 沟通 | 语言是否简洁明确 |\n\n## 三、优势与待改进\n- **优势**：请结合逐题反馈查看。\n- **待改进**：建议针对失分维度补充知识并再次练习。\n\n## 四、学习建议\n- 复习知识库中对应分类的面试要点。\n- 使用 STAR 法则组织项目经历描述。\n\n## 五、录用建议\n建议继续练习 2-3 轮后重新评估。';
  }

  global.LLM = {
    hasApiKey: hasApiKey,
    chat: chat,
    analyzeResume: analyzeResume,
    generateQuestions: generateQuestions,
    evaluateAnswer: evaluateAnswer,
    generateReport: generateReport,
    extractJson: extractJson,
    parseQuestions: parseQuestions
  };
})(window);
