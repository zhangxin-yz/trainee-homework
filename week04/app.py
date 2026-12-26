"""待办清单服务 —— 第 3 版：POST /todos 新增待办。

第 2 版的基础上加了：
1. BadRequest 异常：请求格式不对，统一转成 400
2. parse_new_todo()：校验请求体，返回 (title, done)
3. insert_todo()：INSERT 一行，再查回来返回完整记录
4. do_POST()：读请求体 → 校验 → 入库 → 返回 201

运行：
    python3 app.py
"""

import json
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

# 数据库文件放在脚本同目录下，路径不依赖当前工作目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "todos.db")


# ---------------------------------------------------------------- 数据库

def get_conn():
    """每次请求新建一个连接：sqlite3 的连接默认不能跨线程共用。"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # 让查询结果可以按列名取值
    return conn


def init_db():
    """启动时建表。IF NOT EXISTS 保证重复启动不会清掉已有数据。"""
    with closing(get_conn()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS todos (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT    NOT NULL,
                done       INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
                created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
            """
        )


def row_to_dict(row):
    """把数据库里的一行转成对外返回的 JSON 结构。

    done 在库里是 0/1，对外用布尔值，更符合 JSON 使用者的直觉。
    """
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"]),
        "created_at": row["created_at"],
    }


def list_todos():
    """查出全部待办，按 id 升序，返回 list[dict]。"""
    with closing(get_conn()) as conn:
        rows = conn.execute("SELECT * FROM todos ORDER BY id").fetchall()
    return [row_to_dict(r) for r in rows]


def insert_todo(title, done):
    """插入一条待办，返回刚插入的那一行（带 id 和 created_at）。"""
    with closing(get_conn()) as conn, conn:
        cur = conn.execute(
            "INSERT INTO todos (title, done) VALUES (?, ?)", (title, int(done))
        )
        new_id = cur.lastrowid
    with closing(get_conn()) as conn:
        row = conn.execute("SELECT * FROM todos WHERE id = ?", (new_id,)).fetchone()
    return row_to_dict(row)


# ---------------------------------------------------------------- 请求校验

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


# ---------------------------------------------------------------- HTTP 处理

class TodoHandler(BaseHTTPRequestHandler):
    server_version = "TodoService/1.0"

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, status, message):
        self.send_json(status, {"error": message})

    def do_GET(self):
        parts = urlsplit(self.path)
        if parts.path != "/todos":
            return self.send_error_json(404, "not found: %s" % parts.path)
        self.send_json(200, list_todos())

    def do_POST(self):
        parts = urlsplit(self.path)
        if parts.path != "/todos":
            return self.send_error_json(404, "not found: %s" % parts.path)

        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self.send_error_json(400, "缺少或非法的 Content-Length")

        body = self.rfile.read(length)
        try:
            title, done = parse_new_todo(body)
        except BadRequest as e:
            return self.send_error_json(400, str(e))

        todo = insert_todo(title, done)
        self.send_json(201, todo)


def main():
    init_db()
    httpd = ThreadingHTTPServer(("127.0.0.1", 8000), TodoHandler)
    print("待办清单服务已启动: http://127.0.0.1:8000/todos")
    print("数据库文件: %s" % DB_PATH)
    print("按 Ctrl+C 停止")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
        httpd.server_close()


if __name__ == "__main__":
    main()
