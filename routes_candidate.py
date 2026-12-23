# -*- coding: utf-8 -*-
"""Candidate-side mock interview APIs."""

import json

from flask import Blueprint, request, jsonify, session

import config
from db import get_db, hash_password, new_id, get_user_profile, save_user_profile
from agents.orchestrator import orchestrator
from rag.knowledge_base import kb
from session_store import get_session_store


candidate_bp = Blueprint('candidate', __name__)
interview_store = get_session_store()


def _user():
    uid = session.get('user_id')
    if not uid:
        return None
    conn = get_db()
    row = conn.execute('SELECT id, username, name, email FROM users WHERE id=?', (uid,)).fetchone()
    conn.close()
    return dict(row) if row else None


def _require_user():
    user = _user()
    if not user:
        return None, jsonify({'error': '请先登录'}), 401
    return user, None, None


@candidate_bp.route('/api/auth/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    username = (data.get('username') or '').strip()
    password = (data.get('password') or '').strip()
    name = (data.get('name') or '').strip() or username
    if len(username) < 2 or len(password) < 4:
        return jsonify({'error': '用户名至少2位，密码至少4位'}), 400
    conn = get_db()
    exists = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
    if exists:
        conn.close()
        return jsonify({'error': '用户名已存在'}), 400
    conn.execute(
        'INSERT INTO users (username, password_hash, name, email) VALUES (?,?,?,?)',
        (username, hash_password(password), name, data.get('email', ''))
    )
    conn.commit()
    uid = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()['id']
    conn.close()
    session['user_id'] = uid
    return jsonify({'success': True, 'name': name})


@candidate_bp.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    username = (data.get('username') or '').strip()
    password = (data.get('password') or '').strip()
    conn = get_db()
    row = conn.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
    conn.close()
    if not row or row['password_hash'] != hash_password(password):
        return jsonify({'error': '用户名或密码错误'}), 401
    session['user_id'] = row['id']
    return jsonify({'success': True, 'name': row['name']})


@candidate_bp.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})


@candidate_bp.route('/api/auth/me')
def me():
    user = _user()
    if not user:
        return jsonify({'authenticated': False}), 401
    return jsonify({'authenticated': True, 'user': user})


@candidate_bp.route('/api/candidate/profile')
def profile():
    """候选人画像：跨会话持久化的简历、岗位与历史表现。"""
    user, err, code = _require_user()
    if err:
        return err, code
    prof = get_user_profile(user['id'])
    if not prof or not prof.get('resume'):
        return jsonify({'has_resume': False})
    return jsonify({
        'has_resume': True,
        'resume': prof.get('resume', ''),
        'resume_preview': (prof.get('resume', '') or '')[:300],
        'job_description': prof.get('job_description', ''),
        'last_avg_score': prof.get('last_avg_score'),
        'weak_points': prof.get('weak_points', ''),
        'updated_at': prof.get('updated_at', ''),
    })


@candidate_bp.route('/api/candidate/practice/start', methods=['POST'])
def practice_start():
    user, err, code = _require_user()
    if err:
        return err, code
    data = request.get_json() or {}
    resume = (data.get('resume') or '').strip()
    job = (data.get('job_description') or '').strip()
    history_context = ''

    prof = get_user_profile(user['id'])
    # 复用历史：本次未填新简历 -> 使用上次持久化的简历；岗位未填 -> 沿用上次岗位
    if not resume and prof and prof.get('resume'):
        resume = prof['resume']
        if not job:
            job = prof.get('job_description', '') or '通用岗位'
    if not job:
        job = '通用岗位'
    if not resume:
        return jsonify({'error': '请先填写简历内容，或使用上次保存的简历'}), 400

    # 跨会话个性化：把上次面试暴露的薄弱点注入本次出题
    if prof and prof.get('weak_points'):
        history_context = prof['weak_points']

    kb.initialize()
    result = orchestrator.start_interview(resume, job, history_context)
    result['job_description'] = job
    result['resume_text'] = resume[:1500]

    # 持久化画像：完整简历 + 结构化分析 + 岗位，供下次面试复用
    save_user_profile(
        user['id'],
        resume=resume,
        resume_analysis=str(result.get('resume_analysis', '')),
        job_description=job,
    )

    sid = new_id('practice')
    interview_store.set(sid, result, ttl=config.INTERVIEW_SESSION_TTL)
    return jsonify({
        'success': True,
        'session_id': sid,
        'resume_analysis': str(result.get('resume_analysis', '')),
        'questions': [q.get('text', str(q)) for q in result.get('questions', [])],
        'total_questions': len(result.get('questions', [])),
        'used_last_resume': bool((data.get('resume') or '').strip() == '' and prof and prof.get('resume')),
    })


@candidate_bp.route('/api/candidate/practice/answer', methods=['POST'])
def practice_answer():
    user, err, code = _require_user()
    if err:
        return err, code
    data = request.get_json() or {}
    sid = data.get('session_id', '')
    answer = (data.get('answer') or '').strip()
    state = interview_store.get(sid)
    if not state:
        return jsonify({'error': '会话不存在或已结束'}), 400
    if not answer:
        return jsonify({'error': '请输入回答'}), 400
    response = step_interview(sid, state, answer)
    if response.get('is_complete'):
        completed_state = interview_store.get(sid) or state
        conn = get_db()
        conn.execute(
            'INSERT INTO mock_interviews (id, candidate_id, position, resume_preview, report, scores, score) VALUES (?,?,?,?,?,?,?)',
            (
                sid,
                user['id'],
                completed_state.get('job_description', ''),
                completed_state.get('resume_text', '')[:500],
                response.get('report', ''),
                json.dumps(response.get('scores', {}), ensure_ascii=False),
                response.get('total_score') or 0
            )
        )
        conn.commit()
        conn.close()
        # 回写画像：汇总本次薄弱点 + 平均分，作为下次面试个性化依据
        _update_profile_after_interview(user['id'], completed_state)
    return jsonify(response)


def _update_profile_after_interview(user_id, state):
    """从本次面试评估中汇总薄弱点与平均分，写回候选人画像。"""
    evals = state.get('evaluations', [])
    improvements = []
    totals = []
    for e in evals:
        ev = e.get('evaluation', {}) if isinstance(e.get('evaluation'), dict) else {}
        imps = ev.get('improvements', [])
        if isinstance(imps, list):
            improvements.extend(str(x) for x in imps)
        ts = ev.get('total_score')
        if isinstance(ts, (int, float)):
            totals.append(ts)
    weak = '；'.join(improvements[:8])
    avg = round(sum(totals) / len(totals), 2) if totals else None
    prof = get_user_profile(user_id)
    save_user_profile(
        user_id,
        resume=(prof or {}).get('resume', ''),
        resume_analysis=(prof or {}).get('resume_analysis', '{}'),
        job_description=(prof or {}).get('job_description', ''),
        last_avg_score=avg,
        weak_points=weak,
    )


@candidate_bp.route('/api/candidate/mock/history')
def mock_history():
    user, err, code = _require_user()
    if err:
        return err, code
    conn = get_db()
    rows = conn.execute(
        'SELECT id, position, score, report, scores, created_at FROM mock_interviews WHERE candidate_id=? ORDER BY created_at DESC LIMIT 20',
        (user['id'],)
    ).fetchall()
    conn.close()
    history = []
    for row in rows:
        item = dict(row)
        item['scores'] = json.loads(item['scores']) if item['scores'] else {}
        item['report'] = (item.get('report') or '')[:4000]
        history.append(item)
    average = round(sum(float(item['score'] or 0) for item in history) / len(history), 1) if history else None
    return jsonify({'history': history, 'summary': {'total': len(history), 'average_score': average}})


def step_interview(sid, state, answer):
    idx = state.get('current_question_index', 0)
    total = len(state.get('questions', []))
    if idx >= total:
        return {'error': '所有问题已完成'}
    state = orchestrator.evaluate_answer(state, answer, idx)
    interview_store.set(sid, state, ttl=config.INTERVIEW_SESSION_TTL)

    evaluations = state.get('evaluations', [])
    last_eval = evaluations[-1].get('evaluation', {}) if evaluations else {}
    score = last_eval.get('total_score', 'N/A')
    parts = [f'得分：{score}/10']
    strengths = last_eval.get('strengths', [])
    if strengths:
        parts.append('优点：' + '；'.join(str(s) for s in strengths[:2]))
    improvements = last_eval.get('improvements', [])
    if improvements:
        parts.append('改进点：' + '；'.join(str(s) for s in improvements[:2]))
    model_answer = last_eval.get('model_answer', '')
    if model_answer:
        parts.append('参考答案：' + str(model_answer)[:300])

    new_idx = state.get('current_question_index', idx + 1)
    is_complete = new_idx >= total
    report = ''
    if is_complete:
        final = orchestrator.generate_report(state)
        report = final.get('final_report', '')
        state['final_report'] = report
        interview_store.set(sid, state, ttl=config.INTERVIEW_SESSION_TTL)

    next_question = ''
    if not is_complete and new_idx < total:
        next_question = state['questions'][new_idx].get('text', str(state['questions'][new_idx]))

    return {
        'feedback': '\n\n'.join(parts),
        'current_index': new_idx,
        'total_questions': total,
        'is_complete': is_complete,
        'report': report,
        'next_question': next_question,
        'scores': last_eval.get('scores', last_eval),
        'total_score': last_eval.get('total_score'),
    }
