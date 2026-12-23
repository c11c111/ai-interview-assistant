"""下载 CS-Notes 的 notes/ 知识源到 knowledge/CS-Notes-master/notes/。

CS-Notes 来自 https://github.com/CyC2018/CS-Notes（CC BY-NC-SA 4.0），
本脚本仅按需拉取，不随本仓库分发其内容。
"""

import io
import os
import shutil
import sys
import urllib.request
import zipfile

REPO_URL = "https://github.com/CyC2018/CS-Notes/archive/refs/heads/master.zip"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "knowledge", "CS-Notes-master", "notes")


def main():
    if os.path.isdir(TARGET) and os.listdir(TARGET):
        print(f"知识源已存在：{TARGET}")
        return

    print(f"正在下载 CS-Notes：{REPO_URL}")
    with urllib.request.urlopen(REPO_URL, timeout=120) as resp:
        data = resp.read()

    os.makedirs(os.path.dirname(TARGET), exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        members = [
            m for m in zf.namelist()
            if m.startswith("CS-Notes-master/notes/") and m.endswith(".md")
        ]
        if not members:
            print("未找到 notes/*.md，请检查网络或手动下载 CS-Notes。", file=sys.stderr)
            sys.exit(1)
        for m in members:
            rel = os.path.relpath(m, "CS-Notes-master/notes")
            dest = os.path.join(TARGET, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with zf.open(m) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)

    print(f"完成：{len(members)} 个 markdown 文件 -> {TARGET}")
    print("下一步：python scripts/rebuild_kb.py")


if __name__ == "__main__":
    main()
