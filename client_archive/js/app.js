// ============================================================
// app.js — 客户端模拟面试工作台
// 对应原 templates/mock_interview.html + routes_candidate.py 的
// 前端流程：认证 → 简历输入 → 出题 → 逐题作答 → 反馈 → 报告 → 历史。
// ============================================================
(function () {
  'use strict';

  var PDFJS_CDN = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js';
  var PDFJS_WORKER = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js';

  var sessionId = null;
  var questions = [];
  var currentIndex = 0;
  var authMode = 'login';

  function $(id) { return document.getElementById(id); }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function show(el, visible) {
    if (!el) return;
    if (visible === undefined) el.classList.remove('hidden');
    else el.classList.toggle('hidden', !visible);
  }

  function setStatus(id, text, ok) {
    var el = $(id);
    if (!el) return;
    el.textContent = text || '';
    el.className = 'status' + (ok ? ' ok' : '');
  }

  // ---------------- 认证 ----------------
  function switchAuthTab(mode) {
    authMode = mode;
    $('tabLogin').classList.toggle('active', mode === 'login');
    $('tabRegister').classList.toggle('active', mode === 'register');
    show($('nameField'), mode === 'register');
    $('authBtn').textContent = mode === 'login' ? '登 录' : '注 册';
    $('authMsg').textContent = '';
  }

  async function submitAuth() {
    var username = $('authUsername').value.trim();
    var password = $('authPassword').value.trim();
    var msg = $('authMsg');
    msg.className = 'msg';
    if (username.length < 2 || password.length < 4) {
      msg.textContent = '用户名至少 2 位，密码至少 4 位';
      return;
    }
    var btn = $('authBtn');
    btn.disabled = true;
    try {
      var user;
      if (authMode === 'login') {
        user = await Store.login(username, password);
      } else {
        user = await Store.register(username, password, $('authName').value.trim(), '');
      }
      msg.className = 'msg ok';
      msg.textContent = '登录成功，正在进入工作台...';
      setTimeout(enterMain, 400);
    } catch (e) {
      msg.textContent = e.message || '操作失败';
    } finally {
      btn.disabled = false;
    }
  }

  function enterMain() {
    show($('viewAuth'), false);
    show($('viewMain'), true);
    var user = Store.getCurrentUser();
    $('userName').textContent = user ? (user.name || user.username) : '';
    renderApiStatus();
    loadHistory();
  }

  async function logout() {
    Store.logout();
    sessionId = null;
    questions = [];
    show($('viewMain'), false);
    show($('viewAuth'), true);
  }

  // ---------------- API 设置 ----------------
  function openSettings() {
    var cfg = Store.getApiConfig();
    $('apiKey').value = cfg.apiKey;
    $('apiBase').value = cfg.baseUrl;
    $('apiModel').value = cfg.model;
    show($('settingsModal'), true);
  }

  function closeSettings() {
    show($('settingsModal'), false);
  }

  function saveSettings() {
    Store.setApiConfig({
      apiKey: $('apiKey').value,
      baseUrl: $('apiBase').value,
      model: $('apiModel').value
    });
    renderApiStatus();
    closeSettings();
  }

  function renderApiStatus() {
    var ok = LLM.hasApiKey();
    $('apiStatus').textContent = ok ? '已配置 API Key（在线 AI 模式）' : '未配置 API Key（离线演示模式）';
    $('apiStatus').className = 'api-status' + (ok ? ' ok' : '');
  }

  // ---------------- PDF 简历（浏览器端解析） ----------------
  function ensurePdfJs() {
    return new Promise(function (resolve, reject) {
      if (window.pdfjsLib) { resolve(); return; }
      var s = document.createElement('script');
      s.src = PDFJS_CDN;
      s.onload = function () {
        if (window.pdfjsLib) {
          window.pdfjsLib.GlobalWorkerOptions.workerSrc = PDFJS_WORKER;
          resolve();
        } else {
          reject(new Error('pdf.js 加载失败'));
        }
      };
      s.onerror = function () { reject(new Error('pdf.js 加载失败，请检查网络，或直接粘贴简历文本')); };
      document.head.appendChild(s);
    });
  }

  async function uploadPdf(input) {
    var file = input.files && input.files[0];
    if (!file) return;
    $('fileName').textContent = file.name;
    setStatus('startStatus', '正在加载 PDF 解析器...');
    try {
      await ensurePdfJs();
      setStatus('startStatus', '正在提取 PDF 文本...');
      var arrayBuffer = await new Promise(function (resolve, reject) {
        var reader = new FileReader();
        reader.onload = function () { resolve(reader.result); };
        reader.onerror = function () { reject(new Error('文件读取失败')); };
        reader.readAsArrayBuffer(file);
      });
      var pdf = await pdfjsLib.getDocument({ data: new Uint8Array(arrayBuffer) }).promise;
      var texts = [];
      for (var p = 1; p <= pdf.numPages; p++) {
        var page = await pdf.getPage(p);
        var content = await page.getTextContent();
        var line = content.items.map(function (it) { return it.str || ''; }).join(' ');
        texts.push(line);
      }
      var full = texts.join('\n').replace(/\n{2,}/g, '\n').trim();
      if (!full) throw new Error('未能从 PDF 中提取到文本');
      $('resumeText').value = full;
      setStatus('startStatus', 'PDF 提取成功（' + full.length + ' 字），请核对内容', true);
    } catch (e) {
      setStatus('startStatus', e.message || 'PDF 提取失败');
    }
  }

  // ---------------- 开始模拟面试 ----------------
  async function startInterview() {
    var resume = $('resumeText').value.trim();
    var job = $('jobDesc').value.trim() || '通用岗位';
    if (!resume) {
      setStatus('startStatus', '请先填写简历内容或上传 PDF');
      return;
    }
    var btn = $('startBtn');
    btn.disabled = true;
    setStatus('startStatus', 'AI 正在分析简历并生成面试题，请稍候...');
    try {
      var analysis = await LLM.analyzeResume(resume);
      var questionList = await LLM.generateQuestions(analysis.raw, job, 8);
      sessionId = Store.newId('practice');
      var state = {
        userId: Store.getCurrentUser().id,
        resume_analysis: analysis.raw,
        resume_text: resume.slice(0, 1500),
        job_description: job,
        questions: questionList,
        current_question_index: 0,
        evaluations: []
      };
      Store.setSession(sessionId, state);
      questions = questionList;
      currentIndex = 0;
      $('qTotal').textContent = questions.length;
      show($('interviewBox'), true);
      show($('scorePanel'), false);
      show($('feedback'), false);
      show($('analysisBox'), true);
      $('analysisBox').innerHTML = '';
      showQuestion();
      renderAnalysis(analysis.data || analysis.raw);
      setStatus('startStatus', '已生成 ' + questions.length + ' 道面试题（' + (LLM.hasApiKey() ? '在线 AI' : '离线演示') + '）', true);
    } catch (e) {
      setStatus('startStatus', e.message || '生成失败');
    } finally {
      btn.disabled = false;
    }
  }

  function showQuestion() {
    if (questions.length === 0) return;
    var idx = Math.min(currentIndex, questions.length - 1);
    $('qIndex').textContent = idx + 1;
    $('questionText').textContent = questions[idx].text || String(questions[idx]);
    $('answerText').value = '';
    $('answerText').focus();
  }

  // ---------------- 提交回答 ----------------
  async function submitAnswer() {
    var answer = $('answerText').value.trim();
    var feedback = $('feedback');
    feedback.className = 'feedback';
    if (!sessionId) {
      show(feedback, true);
      feedback.textContent = '请先开始模拟面试';
      return;
    }
    if (!answer) {
      show(feedback, true);
      feedback.textContent = '请先输入回答';
      return;
    }
    var state = Store.getSession(sessionId);
    if (!state) {
      show(feedback, true);
      feedback.textContent = '会话不存在或已结束';
      return;
    }
    var btn = $('answerBtn');
    btn.disabled = true;
    show(feedback, true);
    feedback.textContent = 'AI 正在检索知识库并评估回答...';
    try {
      var question = state.questions[state.current_question_index];
      var techStack = 'Not specified';
      var parsed = LLM.extractJson(state.resume_analysis);
      if (parsed && Array.isArray(parsed.skills)) techStack = parsed.skills.join(', ');

      var kbDocs = KnowledgeBase.search(question.text.slice(0, 100), 3);
      var refLines = [];
      for (var i = 0; i < kbDocs.length; i++) {
        refLines.push('[Reference ' + (i + 1) + '] (Category: ' + kbDocs[i].category + ')');
        refLines.push(kbDocs[i].content);
      }
      var referenceKnowledge = refLines.length
        ? refLines.join('\n')
        : 'No specific reference found in knowledge base. Use your general knowledge.';

      var evaluation = await LLM.evaluateAnswer(question.text, answer, techStack, referenceKnowledge);

      state.evaluations.push({
        question: question.text,
        answer: answer,
        evaluation: evaluation,
        question_index: state.current_question_index
      });
      state.current_question_index += 1;
      Store.setSession(sessionId, state);

      var parts = ['Score: ' + (evaluation.total_score != null ? evaluation.total_score : 'N/A') + '/10'];
      if (Array.isArray(evaluation.strengths) && evaluation.strengths.length) {
        parts.push('Strengths: ' + evaluation.strengths.slice(0, 2).join('; '));
      }
      if (Array.isArray(evaluation.improvements) && evaluation.improvements.length) {
        parts.push('Improvements: ' + evaluation.improvements.slice(0, 2).join('; '));
      }
      if (evaluation.model_answer) parts.push('Model Answer: ' + String(evaluation.model_answer).slice(0, 300));

      feedback.textContent = parts.join('\n\n');
      renderScore(evaluation.scores, evaluation.total_score);

      var isComplete = state.current_question_index >= state.questions.length;
      if (isComplete) {
        var report = await finalizeReport(state);
        show($('interviewBox'), false);
        renderReport(report);
        Store.deleteSession(sessionId);
        sessionId = null;
        await loadHistory();
      } else {
        currentIndex = state.current_question_index;
        if (state.questions[currentIndex]) {
          $('questionText').textContent = state.questions[currentIndex].text;
          $('qIndex').textContent = currentIndex + 1;
        }
      }
    } catch (e) {
      feedback.textContent = e.message || '评估失败';
    } finally {
      btn.disabled = false;
    }
  }

  async function finalizeReport(state) {
    var evals = state.evaluations || [];
    var summaryLines = [];
    var total = 0;
    for (var i = 0; i < evals.length; i++) {
      var ev = evals[i].evaluation || {};
      var score = Number(ev.total_score) || 0;
      total += score;
      summaryLines.push('Q' + (i + 1) + ': ' + String(evals[i].question || '').slice(0, 50) + '... | Score: ' + score + '/10');
    }
    var avg = evals.length ? total / evals.length : 0;
    var summary = 'Average Score: ' + avg.toFixed(1) + '/10\n\n' + summaryLines.join('\n');

    var report = await LLM.generateReport(state.resume_analysis, summary);

    var lastEval = evals.length ? evals[evals.length - 1].evaluation || {} : {};
    Store.addHistory({
      id: sessionId,
      userId: state.userId,
      position: state.job_description || '通用岗位',
      resume_preview: (state.resume_text || '').slice(0, 500),
      report: report,
      scores: JSON.stringify(lastEval.scores || {}),
      score: Math.round(avg * 10) / 10,
      createdAt: new Date().toLocaleString('zh-CN')
    });
    return report;
  }

  // ---------------- 渲染 ----------------
  function renderAnalysis(text) {
    var box = $('analysisBox');
    if (!text) return;
    if (typeof text === 'object') text = JSON.stringify(text);
    var parsed = null;
    try { parsed = JSON.parse(text); } catch (e) { parsed = null; }
    var html = '<div class="section-title">简历分析摘要</div>';
    if (parsed) {
      var skills = Array.isArray(parsed.skills) ? parsed.skills.join('、') : '';
      var strengths = Array.isArray(parsed.strengths) ? parsed.strengths.join('、') : '';
      var weaknesses = Array.isArray(parsed.weaknesses) ? parsed.weaknesses.join('、') : '';
      if (skills) html += '<p>技术栈：' + esc(skills) + '</p>';
      if (strengths) html += '<p>优势：' + esc(strengths) + '</p>';
      if (weaknesses) html += '<p>待提升：' + esc(weaknesses) + '</p>';
    } else {
      html += '<p>' + esc(text) + '</p>';
    }
    box.innerHTML = html;
  }

  function renderScore(scores, total) {
    show($('scorePanel'), true);
    $('totalScore').textContent = total != null ? total : '--';
    var grid = $('dimGrid');
    grid.innerHTML = '';
    if (scores && typeof scores === 'object') {
      var labels = { accuracy: '准确性', completeness: '完整性', depth: '深度', structure: '结构', communication: '表达' };
      Object.keys(labels).forEach(function (k) {
        var item = document.createElement('div');
        item.className = 'dim-item';
        item.innerHTML = '<div class="name">' + labels[k] + '</div><div class="value">' + (scores[k] != null ? scores[k] : '--') + '</div>';
        grid.appendChild(item);
      });
    }
  }

  function renderReport(md) {
    show($('scorePanel'), true);
    var body = $('reportBody');
    if (window.marked && md) {
      body.innerHTML = marked.parse(md);
    } else {
      body.innerHTML = '<pre>' + esc(md || '无报告内容') + '</pre>';
    }
  }

  function loadHistory() {
    var user = Store.getCurrentUser();
    if (!user) return;
    var summaryEl = $('summary');
    var listEl = $('historyList');
    var list = Store.getHistory(user.id);
    var s = Store.getHistorySummary(user.id);
    summaryEl.className = 'empty';
    summaryEl.textContent = s.total
      ? '已完成 ' + s.total + ' 次练习，平均分 ' + (s.average_score != null ? s.average_score : '--') + ' / 10'
      : '暂无历史记录';
    listEl.innerHTML = '';
    list.forEach(function (item) {
      var div = document.createElement('div');
      div.className = 'history-item';
      var scores = {};
      try { scores = JSON.parse(item.scores || '{}'); } catch (e) { scores = {}; }
      var dims = ['accuracy', 'completeness', 'depth', 'structure', 'communication'];
      var dimText = dims.map(function (k) {
        return labels[k] + ':' + (scores[k] != null ? scores[k] : '--');
      }).join(' ');
      div.innerHTML = '<div class="info"><div class="pos">' + esc(item.position || '通用岗位') + '</div>' +
        '<div class="meta">' + esc(item.createdAt || '') + '</div>' +
        '<div class="meta">' + esc(dimText) + '</div></div>' +
        '<div class="history-score">' + (item.score != null ? item.score : '--') + '</div>';
      div.onclick = function () { renderReport(item.report || '暂无报告'); };
      listEl.appendChild(div);
    });
  }
  var labels = { accuracy: '准确性', completeness: '完整性', depth: '深度', structure: '结构', communication: '表达' };

  // ---------------- 初始化 ----------------
  function init() {
    // 暴露给 HTML onclick
    window.switchAuthTab = switchAuthTab;
    window.submitAuth = submitAuth;
    window.logout = logout;
    window.openSettings = openSettings;
    window.closeSettings = closeSettings;
    window.saveSettings = saveSettings;
    window.uploadPdf = uploadPdf;
    window.startInterview = startInterview;
    window.submitAnswer = submitAnswer;

    $('apiBase').value = Store.getApiConfig().baseUrl;
    $('apiModel').value = Store.getApiConfig().model;

    if (Store.getCurrentUser()) {
      enterMain();
    } else {
      show($('viewAuth'), true);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
