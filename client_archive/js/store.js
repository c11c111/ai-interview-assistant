// ============================================================
// store.js — 客户端本地数据层
// 原服务端使用 SQLite(users/mock_interviews) + Redis(面试会话)，
// 纯客户端方案下全部迁移至浏览器 localStorage。
// ============================================================
(function (global) {
  'use strict';

  var PREFIX = 'aiia:';
  var KEYS = {
    users: PREFIX + 'users',
    currentUser: PREFIX + 'current_user',
    sessions: PREFIX + 'interview_sessions',
    history: PREFIX + 'history',
    apiKey: PREFIX + 'api_key',
    apiBase: PREFIX + 'api_base',
    apiModel: PREFIX + 'api_model'
  };

  function read(key, fallback) {
    try {
      var raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (e) {
      return fallback;
    }
  }

  function write(key, value) {
    localStorage.setItem(key, JSON.stringify(value));
  }

  function remove(key) {
    localStorage.removeItem(key);
  }

  function newId(prefix) {
    return prefix + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  }

  // ---- 用户认证（本地模拟，密码仅做演示级 SHA-256） ----
  async function sha256(text) {
    if (global.crypto && global.crypto.subtle) {
      var buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('aiia-salt-' + text));
      return Array.from(new Uint8Array(buf)).map(function (b) { return b.toString(16).padStart(2, '0'); }).join('');
    }
    // 极简降级：非安全上下文下的简单散列
    var h = 0;
    for (var i = 0; i < text.length; i++) { h = ((h << 5) - h + text.charCodeAt(i)) | 0; }
    return 'sha1_' + Math.abs(h).toString(16);
  }

  async function register(username, password, name, email) {
    username = (username || '').trim();
    password = (password || '').trim();
    if (username.length < 2) throw new Error('用户名至少 2 位');
    if (password.length < 4) throw new Error('密码至少 4 位');
    var users = read(KEYS.users, []);
    if (users.some(function (u) { return u.username === username; })) throw new Error('用户名已存在');
    var user = {
      id: newId('u'),
      username: username,
      password_hash: await sha256(password),
      name: (name || '').trim() || username,
      email: (email || '').trim(),
      createdAt: new Date().toLocaleString('zh-CN')
    };
    users.push(user);
    write(KEYS.users, users);
    global.Store.setCurrentUser(user.id);
    return user;
  }

  async function login(username, password) {
    var users = read(KEYS.users, []);
    var user = users.find(function (u) { return u.username === (username || '').trim(); });
    if (!user || user.password_hash !== await sha256((password || '').trim())) {
      throw new Error('用户名或密码错误');
    }
    global.Store.setCurrentUser(user.id);
    return user;
  }

  function getCurrentUser() {
    var id = read(KEYS.currentUser, null);
    if (!id) return null;
    var users = read(KEYS.users, []);
    return users.find(function (u) { return u.id === id; }) || null;
  }

  function setCurrentUser(id) {
    write(KEYS.currentUser, id);
  }

  function logout() {
    remove(KEYS.currentUser);
  }

  // ---- 面试会话（原 Redis/JSON 文件 → localStorage） ----
  function getSession(sid) {
    var sessions = read(KEYS.sessions, {});
    return sessions[sid] || null;
  }

  function setSession(sid, state) {
    var sessions = read(KEYS.sessions, {});
    sessions[sid] = state;
    write(KEYS.sessions, sessions);
  }

  function deleteSession(sid) {
    var sessions = read(KEYS.sessions, {});
    delete sessions[sid];
    write(KEYS.sessions, sessions);
  }

  // ---- 历史记录（原 mock_interviews 表 → localStorage） ----
  function addHistory(item) {
    var history = read(KEYS.history, []);
    history.unshift(item);
    write(KEYS.history, history.slice(0, 50));
  }

  function getHistory(userId) {
    return read(KEYS.history, []).filter(function (h) { return h.userId === userId; });
  }

  function getHistorySummary(userId) {
    var list = getHistory(userId);
    var scores = list.map(function (h) { return Number(h.score) || 0; });
    var average = scores.length ? Math.round(scores.reduce(function (a, b) { return a + b; }, 0) / scores.length * 10) / 10 : null;
    return { total: list.length, average_score: average };
  }

  // ---- API 配置（原 .env → 浏览器本地配置） ----
  function getApiConfig() {
    return {
      apiKey: read(KEYS.apiKey, ''),
      baseUrl: read(KEYS.apiBase, 'https://api.deepseek.com'),
      model: read(KEYS.apiModel, 'deepseek-chat')
    };
  }

  function setApiConfig(cfg) {
    if (cfg.apiKey !== undefined) write(KEYS.apiKey, (cfg.apiKey || '').trim());
    if (cfg.baseUrl !== undefined) write(KEYS.apiBase, (cfg.baseUrl || 'https://api.deepseek.com').trim());
    if (cfg.model !== undefined) write(KEYS.apiModel, (cfg.model || 'deepseek-chat').trim());
  }

  global.Store = {
    KEYS: KEYS,
    register: register,
    login: login,
    getCurrentUser: getCurrentUser,
    setCurrentUser: setCurrentUser,
    logout: logout,
    getSession: getSession,
    setSession: setSession,
    deleteSession: deleteSession,
    addHistory: addHistory,
    getHistory: getHistory,
    getHistorySummary: getHistorySummary,
    getApiConfig: getApiConfig,
    setApiConfig: setApiConfig,
    newId: newId
  };
})(window);
