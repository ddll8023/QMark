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
| 知识库笔记 | 已实现：多知识库、目录树（分组 + 文档）、Markdown 编辑与预览、章节大纲、拖拽排序、导入、回收站 |
| 题库 | 已实现：题目 CRUD、知识库 / 文档 / 小标题三级筛选、表单录入（可粘贴 JSON 回填字段）、与文档小标题的双向关联与跳转、原文删除后自动归档待删除；不含复习调度 |
| 书库 | 未开始，模型已定（书目 / 版本 / 单册三层） |

已实现范围以 [设计基线](docs/DESIGN.md) 为准，本文不复制细节。

## 技术栈

| 层 | 选型 |
| :--- | :--- |
| 交互层 | Vue 3 + TypeScript + Vite |
| 服务层 | FastAPI + SQLAlchemy 2 |
| 存储层 | SQLite（单文件，无独立部署单元） |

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

```bash
# 手动启动
cd backend && uv run uvicorn qmark.main:app --port 28417
cd frontend && npm run dev

# 类型检查
cd frontend && npm run type-check
```

数据库默认位于 `backend/data/qmark.db`，可用 `QMARK_DB_PATH` 覆盖。启动时建表，不自动删库。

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
