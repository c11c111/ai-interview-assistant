# -*- coding: utf-8 -*-
"""面试会话持久化层。

主存储：Redis，适合多进程、跨重启共享面试会话状态。
降级存储：本地 JSON 文件，保证本地开发环境没有 Redis 时仍可持久化。
"""

import json
import sys
import threading
import time
from pathlib import Path

import config


class BaseSessionStore:
    def get(self, key):
        raise NotImplementedError

    def set(self, key, value, ttl=None):
        raise NotImplementedError

    def delete(self, key):
        raise NotImplementedError

    def clear(self):
        raise NotImplementedError


class RedisSessionStore(BaseSessionStore):
    PREFIX = 'aiia:interview_session:'

    def __init__(self, client):
        self.client = client

    def _redis_key(self, key):
        return self.PREFIX + str(key)

    def get(self, key):
        raw = self.client.get(self._redis_key(key))
        return json.loads(raw) if raw else None

    def set(self, key, value, ttl=None):
        self.client.set(
            self._redis_key(key),
            json.dumps(value, ensure_ascii=False),
            ex=ttl or config.INTERVIEW_SESSION_TTL,
        )

    def delete(self, key):
        self.client.delete(self._redis_key(key))

    def clear(self):
        for key in self.client.scan_iter(self.PREFIX + '*'):
            self.client.delete(key)


class FileSessionStore(BaseSessionStore):
    def __init__(self, file_path):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()

    def _read(self):
        if not self.file_path.exists():
            return {}
        try:
            return json.loads(self.file_path.read_text(encoding='utf-8'))
        except Exception:
            return {}

    def _write(self, data):
        self.file_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding='utf-8',
        )

    def get(self, key):
        with self.lock:
            data = self._read()
            item = data.get(str(key))
            if not item:
                return None
            if item.get('expires_at') and item['expires_at'] < time.time():
                data.pop(str(key), None)
                self._write(data)
                return None
            return item.get('value')

    def set(self, key, value, ttl=None):
        with self.lock:
            data = self._read()
            ttl = ttl or config.INTERVIEW_SESSION_TTL
            data[str(key)] = {
                'value': value,
                'expires_at': time.time() + ttl if ttl else None,
            }
            self._write(data)

    def delete(self, key):
        with self.lock:
            data = self._read()
            data.pop(str(key), None)
            self._write(data)

    def clear(self):
        with self.lock:
            self._write({})


_session_store = None


def _try_redis_store():
    try:
        import redis
        client = redis.Redis.from_url(
            config.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        client.ping()
        return RedisSessionStore(client)
    except Exception as exc:
        sys.stderr.write(f'[SessionStore] Redis unavailable, fallback to file: {exc}\n')
        sys.stderr.flush()
        return None


def get_session_store():
    global _session_store
    if _session_store is None:
        _session_store = _try_redis_store() or FileSessionStore(config.INTERVIEW_SESSION_FILE)
    return _session_store
