"""待办清单服务 —— 第 1 版：骨架。

这一版只做三件事：
1. 启动一个 HTTP 服务，监听 127.0.0.1:8000
2. 启动时在 todos.db 里建好 todos 表
3. GET /todos 先返回一个空数组 []（还没接数据库查询）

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
        # 这一版还没查数据库，先返回空数组
        self.send_json(200, [])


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
