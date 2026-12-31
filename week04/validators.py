"""请求校验：把 HTTP 请求里的 JSON 检查一遍，不合法就抛 BadRequest。

这里只管「数据长得对不对」，不碰数据库，也不碰 HTTP 连接。
"""

import json


class BadRequest(Exception):
    """请求格式不对，对应 HTTP 400。"""


def parse_new_todo(body_bytes):
    """校验 POST /todos 的请求体，返回 (title, done)。

    任何不合法的地方都抛 BadRequest，由上层统一转成 400。
    """
    if not body_bytes:
        raise BadRequest("请求体不能为空")

    try:
        data = json.loads(body_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise BadRequest("请求体不是合法的 JSON: %s" % e)

    if not isinstance(data, dict):
        raise BadRequest("请求体必须是一个 JSON 对象，例如 {\"title\": \"买牛奶\"}")

    title = data.get("title")
    if title is None:
        raise BadRequest("缺少字段 title")
    if not isinstance(title, str):
        raise BadRequest("title 必须是字符串")
    title = title.strip()
    if not title:
        raise BadRequest("title 不能为空")
    if len(title) > 200:
        raise BadRequest("title 最长 200 个字符")

    done = data.get("done", False)
    if not isinstance(done, bool):
        raise BadRequest("done 必须是 true 或 false")

    return title, done


def parse_done_update(body_bytes):
    """校验 PATCH /todos/<id> 的请求体，返回 done（布尔值）。

    只接受 {"done": true} 或 {"done": false}，其它情况都抛 BadRequest。
    """
    if not body_bytes:
        raise BadRequest("请求体不能为空")

    try:
        data = json.loads(body_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise BadRequest("请求体不是合法的 JSON: %s" % e)

    if not isinstance(data, dict):
        raise BadRequest("请求体必须是一个 JSON 对象，例如 {\"done\": true}")

    if "done" not in data:
        raise BadRequest("缺少字段 done")

    done = data["done"]
    if not isinstance(done, bool):
        raise BadRequest("done 必须是 true 或 false")

    return done


def parse_todo_id(path):
    """/todos/3 → 3；不是 /todos/<数字> 的路径返回 None。"""
    if not path.startswith("/todos/"):
        return None
    tail = path[len("/todos/"):]
    if not tail.isdigit():
        return None
    return int(tail)
