"""LLM 结构化输出的健壮解析工具。

模型有时会在 JSON 前后追加解释文字、或包一层 Markdown 代码块，
直接 json.loads 会失败。本模块提供容错解析，避免因格式波动导致流程中断。
"""

import json
import re


def extract_json(text):
    """从模型输出中稳健地提取 JSON（对象或数组）。

    依次尝试：
    1. 去掉 Markdown 代码块后的整体解析
    2. 原文整体解析
    3. 截取首个 ``{`` 到最后一个 ``}``
    4. 截取首个 ``[`` 到最后一个 ``]``

    全部失败时返回 None。
    """
    if not text:
        return None
    text = text.strip()

    # 1) 去掉 ```json ... ``` 或 ``` ... ``` 代码块围栏
    fence = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()

    # 2) 原文直接解析
    try:
        return json.loads(text)
    except Exception:
        pass

    # 3) 对象：首个 { 到最后一个 }
    obj_start = text.find('{')
    obj_end = text.rfind('}')
    if obj_start != -1 and obj_end > obj_start:
        try:
            return json.loads(text[obj_start:obj_end + 1])
        except Exception:
            pass

    # 4) 数组：首个 [ 到最后一个 ]
    arr_start = text.find('[')
    arr_end = text.rfind(']')
    if arr_start != -1 and arr_end > arr_start:
        try:
            return json.loads(text[arr_start:arr_end + 1])
        except Exception:
            pass

    return None