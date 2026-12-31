"""HTTP 处理：把请求路由到对应的函数，再把结果写成 JSON / HTML 响应。"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from db import (
    BASE_DIR,
    list_todos,
    insert_todo,
    update_todo,
)
from validators import (
    BadRequest,
    parse_done_update,
    parse_new_todo,
    parse_todo_id,
)

# 一次请求体最大 64 KB，超过视为格式不对
MAX_BODY_BYTES = 64 * 1024


class TodoHandler(BaseHTTPRequestHandler):
    server_version = "TodoService/1.0"

    # ---- 工具方法

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_error_json(self, status, message):
        self.send_json(status, {"error": message})

    def send_index(self):
        """返回前端页面 index.html。"""
        try:
            with open(os.path.join(BASE_DIR, "index.html"), "rb") as f:
                body = f.read()
        except OSError:
            return self.send_error_json(404, "找不到前端页面 index.html")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        """检查 Content-Type 和 Content-Length 并读出请求体；不合法时发 400 并返回 None。"""
        content_type = self.headers.get("Content-Type", "")
        if not content_type.lower().startswith("application/json"):
            self.send_error_json(400, "Content-Type 必须是 application/json")
            return None

        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self.send_error_json(400, "缺少或非法的 Content-Length")
            return None
        if length <= 0 or length > MAX_BODY_BYTES:
            self.send_error_json(400, "请求体长度不合法（需在 1 B ~ 64 KB 之间）")
            return None

        return self.rfile.read(length)

    # ---- 路由

    def do_GET(self):
        parts = urlsplit(self.path)
        if parts.path in ("/", "/index.html"):
            return self.send_index()
        if parts.path != "/todos":
            return self.send_error_json(404, "not found: %s" % parts.path)

        # parse_qs 返回的是 {"q": ["关键词"]}，取第一个值
        q = parse_qs(parts.query).get("q", [""])[0].strip()

        todos = list_todos(q or None)
        if q and not todos:
            return self.send_error_json(404, "没有标题包含 %r 的待办" % q)
        self.send_json(200, todos)

    def do_POST(self):
        parts = urlsplit(self.path)
        if parts.path != "/todos":
            return self.send_error_json(404, "not found: %s" % parts.path)

        body = self.read_body()
        if body is None:
            return
        try:
            title, done = parse_new_todo(body)
        except BadRequest as e:
            return self.send_error_json(400, str(e))

        todo = insert_todo(title, done)
        self.send_json(201, todo)

    def do_PATCH(self):
        parts = urlsplit(self.path)
        todo_id = parse_todo_id(parts.path)
        if todo_id is None:
            return self.send_error_json(404, "not found: %s" % parts.path)

        body = self.read_body()
        if body is None:
            return
        try:
            done = parse_done_update(body)
        except BadRequest as e:
            return self.send_error_json(400, str(e))

        todo = update_todo(todo_id, done)
        if todo is None:
            return self.send_error_json(404, "没有 id 为 %d 的待办" % todo_id)
        self.send_json(200, todo)

    # ---- 日志：只打一行，方便看每次请求

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))
