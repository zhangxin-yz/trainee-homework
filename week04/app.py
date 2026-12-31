"""待办清单服务 —— 阶段一结业小项目。

只用 Python 标准库（http.server + sqlite3），不需要 pip 安装任何东西。

启动：
    python app.py            # 默认监听 127.0.0.1:8000
    python app.py 9000       # 换端口
    PORT=9000 python app.py  # 或者用环境变量

接口：
    GET   /                  前端页面（index.html）
    GET   /todos            返回全部待办（JSON 数组）
    POST  /todos            新增一条待办
    GET   /todos?q=关键词   按关键词过滤标题（不区分大小写），没有匹配返回 404
    PATCH /todos/<id>       修改一条待办的 done（勾选 / 取消勾选）
"""

import json
import os
import sqlite3
import sys
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

# 数据库文件放在脚本同目录下，路径不依赖当前工作目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "todos.db")

# 一次请求体最大 64 KB，超过视为格式不对
MAX_BODY_BYTES = 64 * 1024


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


def list_todos(q=None):
    with closing(get_conn()) as conn:
        if q:
            # 用参数占位符 ?，不拼接字符串，避免 SQL 注入
            rows = conn.execute(
                "SELECT * FROM todos WHERE title LIKE ? ESCAPE '\\' ORDER BY id",
                ("%" + escape_like(q) + "%",),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM todos ORDER BY id").fetchall()
    return [row_to_dict(r) for r in rows]


def insert_todo(title, done):
    with closing(get_conn()) as conn, conn:
        cur = conn.execute(
            "INSERT INTO todos (title, done) VALUES (?, ?)", (title, int(done))
        )
        new_id = cur.lastrowid
    with closing(get_conn()) as conn:
        row = conn.execute("SELECT * FROM todos WHERE id = ?", (new_id,)).fetchone()
    return row_to_dict(row)


def escape_like(text):
    """把 LIKE 里的通配符 % 和 _ 转义掉，让用户输入的 '50%' 按字面匹配。"""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def update_todo(todo_id, done):
    """把一条待办的 done 改成 done，返回更新后的记录；没有这条记录返回 None。"""
    with closing(get_conn()) as conn, conn:
        cur = conn.execute(
            "UPDATE todos SET done = ? WHERE id = ?", (int(done), todo_id)
        )
        if cur.rowcount == 0:
            return None
    with closing(get_conn()) as conn:
        row = conn.execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone()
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


# ---------------------------------------------------------------- HTTP 处理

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


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", 8000))
    init_db()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), TodoHandler)
    print("待办清单服务已启动: http://127.0.0.1:%d/todos" % port)
    print("前端页面: http://127.0.0.1:%d/" % port)
    print("数据库文件: %s" % DB_PATH)
    print("按 Ctrl+C 停止")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
        httpd.server_close()


if __name__ == "__main__":
    main()
