"""待办清单服务 —— 阶段一结业小项目。

只用 Python 标准库（http.server + sqlite3），不需要 pip 安装任何东西。

文件分工：
    app.py          入口：解析端口、建表、启动服务器
    handler.py      HTTP 处理：路由、响应、日志
    validators.py   请求校验：JSON 检查，不合法抛 BadRequest
    db.py           数据库：连接、建表、查询、新增、修改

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

import os
import sys
from http.server import ThreadingHTTPServer

from db import DB_PATH, init_db
from handler import TodoHandler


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
