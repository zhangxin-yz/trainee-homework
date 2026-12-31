"""数据库访问：连接、建表、查询、新增、修改。

所有 SQL 都用参数占位符 ?，不拼接字符串，避免 SQL 注入。
"""

import os
import sqlite3
from contextlib import closing

# 数据库文件放在本文件同目录下，路径不依赖当前工作目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "todos.db")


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


def escape_like(text):
    """把 LIKE 里的通配符 % 和 _ 转义掉，让用户输入的 '50%' 按字面匹配。"""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_todos(q=None):
    """查待办列表：q 为空查全部，否则按标题模糊匹配。"""
    with closing(get_conn()) as conn:
        if q:
            rows = conn.execute(
                "SELECT * FROM todos WHERE title LIKE ? ESCAPE '\\' ORDER BY id",
                ("%" + escape_like(q) + "%",),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM todos ORDER BY id").fetchall()
    return [row_to_dict(r) for r in rows]


def insert_todo(title, done):
    """插入一条待办，返回插入后的整条记录。"""
    with closing(get_conn()) as conn, conn:
        cur = conn.execute(
            "INSERT INTO todos (title, done) VALUES (?, ?)", (title, int(done))
        )
        new_id = cur.lastrowid
    with closing(get_conn()) as conn:
        row = conn.execute("SELECT * FROM todos WHERE id = ?", (new_id,)).fetchone()
    return row_to_dict(row)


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
