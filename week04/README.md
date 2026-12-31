# 第 4 周 · 阶段一结业项目

截止：2026-12-29 23:59（北京时间）

## 要交什么

待办清单服务，要求见[课程页](https://minrit.github.io/trainee-2027/)「阶段一验收」：

- 用 Python 写，数据存 SQLite
- `GET /todos`、`POST /todos`、`GET /todos?q=关键词`
- 这个文件夹里的 README 要写清楚从零开始怎么跑起来，并附 curl 调用示例
- 至少 5 次能看懂在改什么的提交

## 我的说明

用 Python 标准库（`http.server` + `sqlite3`）写的待办清单服务，不依赖第三方包。数据存在同目录的 `todos.db`，重启后还在。

### 文件分工

| 文件 | 管什么 |
| --- | --- |
| `app.py` | 入口：解析端口、建表、启动服务器 |
| `handler.py` | HTTP 处理：路由、输出 JSON / HTML 响应、访问日志 |
| `validators.py` | 请求校验：检查 JSON 字段，不合法抛 `BadRequest` |
| `db.py` | 数据库：连接、建表、查询、新增、修改 |
| `index.html` | 前端页面 |

四个 `.py` 要放在同一个文件夹里，`app.py` 会 import 另外三个。

每个文件里有什么：

- `app.py`：`main()`
- `handler.py`：`TodoHandler`，里面有 `do_GET` / `do_POST` / `do_PATCH` 三个处理请求的方法，`send_json` / `send_error_json` / `send_index` / `read_body` 四个工具方法，还有重写的 `log_message`
- `validators.py`：`parse_new_todo()`、`parse_done_update()`、`parse_todo_id()`，以及异常 `BadRequest`
- `db.py`：`get_conn()`、`init_db()`、`row_to_dict()`、`escape_like()`、`list_todos()`、`insert_todo()`、`update_todo()`

### 十次提交

1. **项目骨架，建表与数据库连接**：服务能启动、建 `todos` 表、`GET /todos` 先返回 `[]`、加 `.gitignore`
2. **GET /todos 返回全部待办**：加 `row_to_dict()` 和 `list_todos()`
3. **POST /todos 新增待办**：请求体校验 + `insert_todo()`，成功 201、格式不对 400
4. **GET /todos?q= 关键词过滤**：加 `escape_like()`，搜不到 404
5. **POST 请求校验补严**：Content-Type 必须是 `application/json`，请求体不超过 64 KB
6. **支持换端口，补充 README**
7. **加前端页面**：新增 `index.html`，`GET /` 返回这个页面，页面上能看列表、新增、搜索
8. **待办可勾选完成**：`PATCH /todos/<id>` 修改 `done`，页面上勾选框可以勾选 / 取消，状态存进数据库
9. **按功能拆文件**：`app.py` 拆成 `app.py`（入口）、`handler.py`（HTTP 处理）、`validators.py`（请求校验）、`db.py`（数据库），功能不变
10. **README 补上每个文件里的函数清单**

### 怎么跑起来

先拿到代码（已经克隆过的跳过这步）：

```bash
git clone https://github.com/zhangxin-yz/trainee-homework.git
cd trainee-homework/week04
python3 app.py
```

Windows 上把 `python3` 换成 `python` 或 `py`。需要 Python 3.7 或更高版本（用到的 `ThreadingHTTPServer` 是 3.7 才加入标准库的）。

看到这几行就启动了（数据库路径是你自己机器上的实际路径）：

```
待办清单服务已启动: http://127.0.0.1:8000/todos
前端页面: http://127.0.0.1:8000/
数据库文件: …/week04/todos.db
按 Ctrl+C 停止
```

换端口：`python3 app.py 9000`。第一次启动会自动建 `todos.db`，按 Ctrl+C 停掉再启动，数据还在。

启动后在浏览器打开 <http://127.0.0.1:8000/> 就是前端页面（换端口就改成对应的端口）。

### 接口

| 方法 | 路径 | 说明 | 状态码 |
| --- | --- | --- | --- |
| GET | `/` | 前端页面（`index.html`） | 200 |
| GET | `/todos` | 返回全部待办（JSON 数组） | 200 |
| GET | `/todos?q=关键词` | 按标题过滤，搜不到返回 404 | 200 / 404 |
| POST | `/todos` | 新增一条，请求体 `{"title": "..."}` | 201 |
| PATCH | `/todos/<id>` | 修改一条的完成状态，请求体 `{"done": true}` | 200 |

出错时返回 `{"error": "说明"}`，格式不对返回 400。

### curl 调用示例

以下命令假设服务在 `http://127.0.0.1:8000` 上运行，在另一个终端里执行。Windows 上建议在 WSL 里执行（Git Bash、cmd、PowerShell 传中文参数会乱码）。

**1. 查看全部 → 200**

```bash
curl http://127.0.0.1:8000/todos
```

![查看全部待办](images/01-get-todos.png)

**2. 新增一条 → 201**

```bash
curl -i -X POST http://127.0.0.1:8000/todos \
  -H "Content-Type: application/json" \
  -d '{"title": "做测试"}'
```

![新增一条](images/02-post-todo.png)

**3. 按关键词过滤 → 200**

```bash
curl -G --data-urlencode "q=测试" http://127.0.0.1:8000/todos
```

![关键词过滤](images/03-search.png)

**4. 查不到 → 404**

```bash
curl -i -G --data-urlencode "q=不存在的词" http://127.0.0.1:8000/todos
```

![查不到返回 404](images/04-search-404.png)

**5. 格式不对 → 400（缺 title、不是合法 JSON、Content-Type 不对）**

```bash
curl -i -X POST http://127.0.0.1:8000/todos -H "Content-Type: application/json" -d '{}'
curl -i -X POST http://127.0.0.1:8000/todos -H "Content-Type: application/json" -d 'not json'
curl -i -X POST http://127.0.0.1:8000/todos -H "Content-Type: " -d '{"title": "做测试"}'
```

![请求格式不对返回 400](images/05-bad-request.png)

**6. 重启后数据还在**

停掉服务再 `python3 app.py` 启动，再 `curl http://127.0.0.1:8000/todos`，数据还在。

![重启后数据还在](images/06-persist.png)

**7. 勾选 / 取消勾选 → 200（页面上点方框调的就是这个）**

```bash
curl -i -X PATCH http://127.0.0.1:8000/todos/1 \
  -H "Content-Type: application/json" \
  -d '{"done": true}'
```

### 前端页面

`index.html` 是纯 HTML + CSS + JavaScript，不依赖任何框架和 CDN。页面打开后直接调上面的接口：

- 打开页面：`GET /todos`，列出全部待办（显示标题、id、创建时间，已完成的标题带删除线）
- 输入内容点「添加」：`POST /todos`，成功后清空输入框并刷新列表
- 输入关键词点「搜索」：`GET /todos?q=关键词`，搜不到时页面会显示 404 的提示
- 点「显示全部」：清空关键词，回到全部列表
- 勾选 / 取消勾选待办前面的方框：`PATCH /todos/<id>`，把 `done` 存进数据库，重新打开页面或重启服务后状态还在

`GET /` 由 `handler.py` 里的 `send_index()` 返回同目录的 `index.html`，所以页面和接口在同一个端口，没有跨域问题。

### 遇到的问题

- `sqlite3` 连接不能跨线程用，所以每次请求新建连接
- `LIKE` 里的 `%`、`_` 是通配符，搜「50%」会误匹配，所以加了 `escape_like` 和 `ESCAPE '\'`
- curl 在 URL 里直接写中文会乱码，要用 `-G --data-urlencode`
