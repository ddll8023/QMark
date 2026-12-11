# QMark

面向个人的「来源 → 理解 → 检验」闭环系统。书库是来源层，Markdown 笔记是理解层，题库是检验层。

不是三个模块并列，而是同一条知识链的三个视图，靠两类稳定标识串联：

```
书籍 / 文献            笔记（Markdown）              题库
书目 → 版本 → 单册  →  文档 → 章节（UUID 锚点）  →  题目
        │                      │                        │
        └── book_id ───────────┴── section_anchor ──────┘
```

- **书目 ID**：书 → 笔记的弱关联，可空。一篇笔记可以不来自任何书。
- **章节锚点**：笔记 → 题目的强关联。锚点是写入源文的 UUID 标记，标题改字不失效。
- **题库**：检验层，本期只到题目与练习；到期队列与复习记录尚未开始。

## 当前状态

| 模块 | 状态 |
| :--- | :--- |
| 知识库笔记 | 已实现：多知识库、目录树（分组 + 文档）、Markdown 编辑与预览、章节大纲、拖拽排序、导入与单篇导出 Markdown、回收站 |
| 题库 | 已实现：题目 CRUD、知识库 / 文档 / 小标题三级筛选、题目序号显示与升 / 降序切换、按当前筛选出题（限量、可按重要性加权、交卷即弃）、表单录入（可粘贴 JSON 回填字段）、与文档小标题的双向关联与跳转、阅读侧点题就地预览、原文删除后自动归档待删除（含批量清理与回收站引导）；不含复习调度 |
| 访问控制 | 已实现：单账号初始化与登录，会话存服务端，除 `/api/auth/*`、`/health` 与 `/api/health` 外全部要求登录；不开放注册、不支持找回密码 |
| 界面设置 | 已实现：主题（浅色 / 深色 / 跟随系统）、阅读字号、默认打开方式、导入跳过同名；保存在本机浏览器 |
| 书库 | 未开始，模型已定（书目 / 版本 / 单册三层） |

已实现范围以 [设计基线](docs/DESIGN.md) 为准，本文不复制细节。

## 技术栈

| 层 | 选型 |
| :--- | :--- |
| 交互层 | Vue 3 + TypeScript + Vite |
| 服务层 | FastAPI + SQLAlchemy 2 |
| 存储层 | MySQL（InnoDB、utf8mb4） |

## 运行

依赖：Python ≥ 3.13（uv 管理）、Node.js（npm 管理）。

```bash
# 双启（Windows）
scripts\start-dev.cmd

# 双启（macOS / Linux）
./scripts/start-dev.command

# 单启
scripts/start-dev.cmd --backend
scripts/start-dev.cmd --frontend
```

端口：API `28417`、Web `28418`。脚本不自动安装依赖，缺依赖时给出安装命令。

启动脚本会注入本地开发默认值（`QMARK_DATABASE_URL=sqlite:///./data/qmark.db`、`QMARK_COOKIE_SECURE=false`、`QMARK_LOG_LEVEL=DEBUG`、`QMARK_LOG_FILE=./data/logs/qmark.log`）；外部已设置的环境变量优先，需要连服务端 MySQL 时先设置再启动（见「部署 → 本地开发（连服务端库）」）。手动启动没有注入，必须显式给出连接串（代码层无默认值，缺失即报错并打印示例）。

```bash
# 手动启动（Windows 用 set 传环境变量，macOS 用下面的写法）
cd backend && QMARK_DATABASE_URL='sqlite:///./data/qmark.db' QMARK_COOKIE_SECURE=false uv run uvicorn qmark.main:app --port 28417
cd frontend && npm run dev

# 类型检查
cd frontend && npm run type-check
```

## 日志

后端日志常驻 stdout，开发脚本另写一份到 `backend/data/logs/`（随 `backend/data/` 一起不入库），按天轮转并保留固定天数。级别、格式（text / json）、落盘路径、保留天数与 SQL 打印由 `QMARK_LOG_*` 控制，定义见 `backend/src/qmark/core/config.py` 的 `log_*()`；未设置 `QMARK_LOG_FILE` 时只写 stdout，由部署侧的进程管理收集。

每个请求带 `X-Request-Id`，响应头与后端日志同值；前端开发控制台输出失败详情时会带上该值，用于与后端记录对号。

## 部署

### 服务端（阿里云 ECS 8.162.1.102，MySQL 与后端同机）

与 `408web`、`videosearch` 同级，一项目一目录：

| 对象 | 值 |
| :--- | :--- |
| 站点目录 | `/www/wwwroot/qmark` |
| 后端目录 | `/www/wwwroot/qmark/backend` |
| 前端站点 | 宝塔「HTML 项目」`8.162.1.102_7789`，root `/www/wwwroot/qmark/frontend/dist` |
| 接口反代 | `:7789/api/` → `127.0.0.1:28417` |
| 进程托管 | 宝塔「Python 项目」`qmark`，脚本 `/www/server/python_project/vhost/scripts/qmark_cmd.sh` |
| 访问地址 | `http://8.162.1.102:7789` |

建库与账号（服务器 MySQL 是 5.7，collation 用 `utf8mb4_general_ci`；8.0 才可用 `utf8mb4_0900_ai_ci`）：

```sql
CREATE DATABASE qmark CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
CREATE USER 'qmark'@'localhost' IDENTIFIED BY '<password>';
GRANT ALL PRIVILEGES ON qmark.* TO 'qmark'@'localhost';
```

依赖安装：服务器系统 Python 为 3.11，不满足 `requires-python >= 3.13`，由 uv 自带解释器承担：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
cd /www/wwwroot/qmark/backend
uv python install 3.13
uv sync
```

环境变量写在 `/etc/systemd/system/qmark.service`：

```
QMARK_DATABASE_URL=mysql+pymysql://qmark:<password>@127.0.0.1:3306/qmark?charset=utf8mb4
QMARK_COOKIE_SECURE=false
```

**未启用 HTTPS 前 `QMARK_COOKIE_SECURE` 必须为 `false`**：为 `true` 时浏览器会丢弃 `Secure` Cookie，表现为登录成功后立刻回到登录页。换成 HTTPS 后再改 `true`。

结构变更由 alembic 管理。不要依赖启动时的 `create_all`——它只建缺失表，**不会加列、不会改列类型**，模型改动不会自动落到线上。

```bash
cd backend
export QMARK_DATABASE_URL='mysql+pymysql://qmark:<password>@127.0.0.1:3306/qmark?charset=utf8mb4'

# 部署前：先把线上库升到最新版本
uv run alembic upgrade head

# 跨方言兜底：确认线上实际结构与应用模型一致
uv run python scripts/check_schema.py
```

两者分工不同：`alembic` 只保证「它执行过的迁移」都跑过，看不到库里被人手工改过、或从未纳入迁移的差异；`check_schema.py` 直接反射线上真实结构逐列比对，能抓到这类漂移。退出码非 0 即存在阻断项（缺列、类型族不符、代码允许空值而线上 `NOT NULL`、线上缺唯一约束），需先手工 `ALTER` 或补一条迁移再启动服务。

**已有库首次接入**（当前线上与本地库都已执行过）：用 `alembic stamp head` 标记为基线，**不要用 `upgrade`**，否则 baseline 脚本会重复建表并失败。

```bash
uv run alembic stamp head
```

改模型的固定流程：改 `models.py` → `uv run alembic revision --autogenerate -m "说明"` → 人工审阅生成的脚本（重点看默认值、类型、`MEDIUMTEXT` 变体）→ `upgrade head`。`alembic.ini` 必须保持纯 ASCII，alembic 用系统本地编码读取它，中文注释在 GBK 环境下会直接解析失败。

启动时按模型建表并确保暂存箱存在，不自动删库。首次打开页面时库中无账号，会进入「设置账号」：用户名 3–32 位（字母、数字、`_`、`-`），密码至少 8 位；创建后直接登录，此后只提供登录，不支持找回密码。

QMark 在面板两处可见：「Python 项目」下的 `qmark` 与「HTML 项目」下的 `8.162.1.102_7789`，启停、日志与配置都在面板内操作。

用 uv 建的虚拟环境默认只有 `pip3`、没有 `pip`，而宝塔准备 Python 项目时要求 `.venv/bin/pip` 存在，缺失会让准备阶段失败、项目起不来。部署后补一条软链：

```bash
ln -s pip3 /www/wwwroot/qmark/backend/.venv/bin/pip
```

### 本地开发（连服务端库）

本机 3306 常被本地 MySQL 占用，隧道映射到 13306：

```bash
ssh -N -L 13306:127.0.0.1:3306 root@<server>
export QMARK_DATABASE_URL='mysql+pymysql://qmark:<password>@127.0.0.1:13306/qmark?charset=utf8mb4'
```

`QMARK_DATABASE_URL` 是必填项：缺失时后端启动即报错并打印两种形态的示例，不提供默认值。

## 文档

| 文档 | 用途 |
| :--- | :--- |
| [项目结构](docs/项目结构文档.md) | 代码地图、模块边界、状态归属，改代码前先读 |
| [设计基线](docs/DESIGN.md) | 技术选型、设计决策与阶段进度 |
| [需求原文](docs/v1.md) | V1 需求范围与不做项 |
| [参考资料](docs/参考资料/README.md) | 图书馆学书目模型、外部工具对照，用于判断「该不该做、该怎么做」 |
| [开源项目参考](docs/开源项目参考/README.md) | 思源、Joplin 的能力对照 |

## 边界

不做：借阅流通与读者管理（ILS 业务）、全宗级多级著录、多用户协作与共享牌组、在线阅读器、云同步与账号体系。

个人单机场景，不处理并发编辑冲突。
