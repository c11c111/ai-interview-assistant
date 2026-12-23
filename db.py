# -*- coding: utf-8 -*-
"""Database layer for user accounts, mock interview records and candidate pool."""

import os
import sqlite3
import hashlib
import datetime


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'data', 'mock_interview.db')


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            name TEXT DEFAULT '',
            email TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS mock_interviews (
            id TEXT PRIMARY KEY,
            candidate_id INTEGER NOT NULL,
            position TEXT DEFAULT '',
            resume_preview TEXT DEFAULT '',
            report TEXT DEFAULT '',
            scores TEXT DEFAULT '{}',
            score REAL DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            position TEXT NOT NULL,
            resume TEXT DEFAULT '',
            report TEXT DEFAULT '',
            scores TEXT DEFAULT '{}',
            total_score REAL DEFAULT 0,
            source TEXT DEFAULT '社招',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS user_profiles (
            user_id INTEGER PRIMARY KEY REFERENCES users(id),
            resume TEXT DEFAULT '',
            resume_analysis TEXT DEFAULT '{}',
            job_description TEXT DEFAULT '',
            last_avg_score REAL,
            weak_points TEXT DEFAULT '',
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );
    ''')
    conn.commit()
    conn.close()
    _seed_candidates()


def get_user_profile(user_id):
    """读取候选人画像（跨会话持久化的简历与历史表现）。"""
    conn = get_db()
    row = conn.execute('SELECT * FROM user_profiles WHERE user_id=?', (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def save_user_profile(user_id, resume='', resume_analysis='{}', job_description='',
                      last_avg_score=None, weak_points=''):
    """写入/更新候选人画像，供跨会话个性化复用。"""
    conn = get_db()
    conn.execute('''
        INSERT INTO user_profiles
            (user_id, resume, resume_analysis, job_description, last_avg_score, weak_points, updated_at)
        VALUES (?,?,?,?,?,?, datetime('now','localtime'))
        ON CONFLICT(user_id) DO UPDATE SET
            resume = excluded.resume,
            resume_analysis = excluded.resume_analysis,
            job_description = excluded.job_description,
            last_avg_score = excluded.last_avg_score,
            weak_points = excluded.weak_points,
            updated_at = excluded.updated_at
    ''', (user_id, resume, resume_analysis, job_description, last_avg_score, weak_points))
    conn.commit()
    conn.close()


def _seed_candidates():
    conn = get_db()
    count = conn.execute('SELECT COUNT(*) AS c FROM candidates').fetchone()['c']
    if count:
        conn.close()
        return
    samples = [
        ('张伟', 'Python 后端开发工程师', '3 年后端经验，熟悉 Flask/Django/MySQL/Redis/Docker，主导过电商订单系统高并发改造。',
         '技术准确性 8，表达沟通 8，深度与广度 8，问题解决能力 9', '{"technical_accuracy":8,"communication":8,"depth_breadth":8,"problem_solving":9}', 8.2, '内推'),
        ('李娜', 'Java 后端开发工程师', '2 年 Java 经验，熟悉 Spring Boot/MyBatis/Kafka，参与过支付系统开发。',
         '技术准确性 7，表达沟通 8，深度与广度 7，问题解决能力 8', '{"technical_accuracy":7,"communication":8,"depth_breadth":7,"problem_solving":8}', 7.5, '社招'),
        ('王强', '前端开发工程师', '4 年前端经验，熟悉 React/Vue/TypeScript/工程化，负责过中台系统前端架构。',
         '技术准确性 9，表达沟通 8，深度与广度 9，问题解决能力 8', '{"technical_accuracy":9,"communication":8,"depth_breadth":9,"problem_solving":8}', 8.8, '内推'),
        ('赵敏', '机器学习工程师', '硕士学历，熟悉 PyTorch/Scikit-learn/NLP，有文本分类与推荐系统项目经验。',
         '技术准确性 8，表达沟通 7，深度与广度 9，问题解决能力 8', '{"technical_accuracy":8,"communication":7,"depth_breadth":9,"problem_solving":8}', 8.0, '社招'),
        ('陈杰', '测试开发工程师', '3 年测试开发经验，熟悉 pytest/Selenium/自动化测试框架搭建，熟悉 CI/CD 流程。',
         '技术准确性 7，表达沟通 8，深度与广度 7，问题解决能力 8', '{"technical_accuracy":7,"communication":8,"depth_breadth":7,"problem_solving":8}', 7.6, '社招'),
    ]
    for row in samples:
        conn.execute(
            'INSERT INTO candidates (name, position, resume, report, scores, total_score, source) VALUES (?,?,?,?,?,?,?)',
            row
        )
    conn.commit()
    conn.close()


def hash_password(password, salt='ai-interview-salt'):
    return hashlib.sha256((salt + password).encode('utf-8')).hexdigest()


def new_id(prefix):
    return prefix + datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')
