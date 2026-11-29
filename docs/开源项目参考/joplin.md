# Joplin

返回 [开源项目参考](README.md)。本文是外部项目的参考记录，不是本项目的模块文档。

## 基本信息

| 项 | 值 |
| --- | --- |
| 仓库 | `laurent22/joplin` |
| 官网 | https://joplinapp.org |
| 文档 | https://joplinapp.org/help/ |
| 定位 | 免费、开源、离线优先的 Markdown 笔记与待办应用，以笔记本组织大量笔记，支持标签、搜索与跨设备同步 |
| 主语言（仓库统计） | TypeScript |
| 默认分支 | `dev` |
| 最新 Release | `v3.7.24`（2026-11-19） |
| Star / Fork | 57403 / 6481 |
| 未关闭 Issue | 669 |
| 分发形态 | Electron 桌面（`.dmg`、`.pkg`、`Setup.exe`、`.AppImage`、`.deb`）、`JoplinPortable.exe` 便携版、`app-cli` 命令行版、Android/iOS 应用、Web Clipper 浏览器扩展、Joplin Server（独立许可） |

以上数值核实于 2026-11-29，仅为快照。

仓库创建于 2017-01-16，最后推送时间为 2026-11-29。

## 许可证

根 `LICENSE` 的声明方式与常见单许可仓库不同，需按目录读：

- 默认许可为 **AGPL-3.0-or-later**（原文：*All code in this repository is licensed under the AGPL-3.0-or-later License unless a directory contains a LICENSE or LICENSE.md file*）。
- 子目录若含 `LICENSE` 或 `LICENSE.md`，则该子目录适用该文件，不再适用 AGPL。文件明确以 `packages/server` 为例。
- 商标：Joplin® 为 JOPLIN SAS 在欧盟注册的商标（申请号 018544315）。
- Logo 与图标：版权归 Laurent Cozic 所有，保留全部权利，未经许可不得使用。

按目录核实 `packages/server/LICENSE.md`，实际内容为 **Joplin Server Personal Use License v.1（2021-12-21）**，不是 AGPL。条款要点：

- 授予全球、非独占、免版税、**可撤销**的使用许可。
- 仅限个人非商业用途：不得用于商业目的，不得收费提供访问，不得在自有基础设施上安装后向第三方收费，不得将访问权授予从事商业活动的主体。
- 禁止将软件的任何部分并入其他程序、修改、创作衍生作品或再分发。
- 用户提交的内容授予许可方无限制、可再许可、永久的处理权。
- 适用法国法律，争议由伦敦法院专属管辖。

仓库 API 的 `license.spdx_id` 为 `NOASSERTION`，与根 `LICENSE` 并不矛盾：根文件含额外声明文字（目录例外、商标、图标条款），GitHub 无法将其识别为标准 AGPL 文本。以实际文件内容为准。

结论：`packages/lib`、`packages/app-desktop`、`packages/app-mobile`、`packages/app-cli` 等无独立许可文件的目录适用 AGPL-3.0-or-later；`packages/server` 不可当作开源代码使用；Logo 与图标无论何目录都不可复用。

## 技术栈

| 层 | 组成 |
| --- | --- |
| 核心库 `packages/lib` | TypeScript；笔记、笔记本、标签、同步、加密、搜索的模型与业务逻辑集中在此，桌面与移动端共用 |
| 桌面 `packages/app-desktop` | Electron 42.11.18 + React 19.1.5；SQLite 驱动 `sqlite3`，另有 `sqlite-vec` 用于向量检索 |
| 移动 `packages/app-mobile` | React Native 0.86.3 + Expo 57 |
| 命令行 `packages/app-cli` | Node 运行，与桌面共用 `lib` |
| 服务端 `packages/server` | 独立许可（见上节），非 AGPL |

组件与能力的对应关系：笔记列表的多选、排序、回收站都实现在 `packages/lib/models` 与 `app-desktop/gui/NoteList` 之间——模型层负责 `deleted_time` 过滤与 `sortNotes` 排序，界面层只维护 `selectedNoteIds` 数组。这种「模型管状态、界面管选择」的划分是它列表能力稳定的原因。

## 能力清单

以下按官方 `README.md` 的产品介绍分组记录。

| 分组 | 能力 |
| --- | --- |
| 笔记与组织 | Markdown 笔记与待办、按笔记本（notebooks）组织、搜索、复制、打标签、可用外部文本编辑器修改源文件 |
| 导入 | Evernote 导出文件（`.enex`）导入，含格式化内容转 Markdown、资源文件（图片附件）、元数据（地理位置、创建/更新时间）；普通 Markdown 文件导入 |
| 数据与同步 | 离线优先，数据始终保存在本机；端到端加密同步；同步目标 Nextcloud、Dropbox、OneDrive、Joplin Cloud |
| 检索 | 全平台全文搜索 |
| 扩展 | 插件与主题，可自建插件与主题 |
| 平台 | Windows、Linux、macOS、Android、iOS |
| 采集 | Web Clipper，支持 Firefox 与 Chrome，可保存网页与截图 |

管理相关能力从源码确认（官方功能页未单列）：

| 能力 | 源码依据 |
| --- | --- |
| 笔记本可嵌套 | `packages/lib/models/Folder.ts` 以 `parent_id` 组织父子关系 |
| 软删除与回收站 | `packages/lib/models/Note.ts` 与 `Folder.ts` 均含 `deleted_time`；查询默认追加 `deleted_time = 0` 条件 |
| 清空回收站 | `packages/app-desktop/commands/emptyTrash.ts` |
| 笔记多选 | `NoteList2.tsx` 以 `props.selectedNoteIds` 数组承载选择态，并绑定 `useOnKeyDown` 支持键盘多选 |
| 多字段排序 | `Note.ts` 的 `sortNotes(notes, orders, uncompletedTodosOnTop)` 支持多组 `{by, dir}`，并有自定义 `order` 字段与并列时的确定性兜底 |
| 历史版本恢复 | `packages/app-desktop/commands/restoreNoteRevision.ts` |

## 与本项目的对照

总体结论：3 项实质重合（Markdown 文档、单文件 `.md` 导入、本地优先存储），4 项部分重合（组织维度、删除策略、列表能力、检索），对方独有的能力集中在同步与生态一侧，共 6 类。

### 实质重合

| 本项目能力 | 对方对应 | 关键差异 |
| --- | --- | --- |
| Markdown 文档 CRUD（`documents` 表 + `frontend/src/components/DocumentEditor.vue`） | 笔记 CRUD，正文为 Markdown | 本项目把标题、分类、大纲快照与正文放同一张表；对方 `Note` 另有 `is_todo`、`todo_due`、`markup_language`、`order`、`share_id` 等字段，模型面更宽 |
| 单个 `.md` 文件导入（`documents/service.py:import_document`） | 普通 Markdown 文件导入 | 本项目限 2MB、UTF-8，导入时注入章节锚点；对方导入后作为独立笔记，保留原文件名与时间戳 |
| 本地优先存储 | SQLite 本地库，离线可用 | 本项目单文件 `backend/data/qmark.db`；对方本地 SQLite 之外还有同步状态、加密元数据与冲突处理 |

### 部分重合

| 本项目能力 | 对方对应 | 差异 |
| --- | --- | --- |
| 单级分类（`categories` 表） | 笔记本（`Folder.parent_id` 可嵌套）+ 标签（多对多） | 本项目是单层容器，一个文档归属一个分类或未分类；对方是「树形容器 + 平级标签」双维度，同一笔记可同时属于一个笔记本和多个标签。组织表达力不同，不是同一模型 |
| 文档删除（`documents/service.py:delete_document`） | `deleted_time` 软删除 + 回收站 + 清空 | 双方均为软删除，差异在清理方式：对方提供独立「清空回收站」命令并区分正常/回收站查询；本项目 `delete_document` 写 `deleted_at`，`purge_document` 逐篇物理删除，无批量清空 |
| 文档列表（`documents/service.py:list_documents`） | 笔记列表 | 本项目按 `deleted_at` 区分正常与回收站，支持 `sort_by`/`sort_dir` 与分类维度筛选；对方另有多选与键盘操作、可配置列，列表层的交互深度仍高于本项目 |
| 题库检索（阶段三规划 `questions/list` 按文档/章节/题型筛选） | 全文搜索 + 标签筛选 | 本项目的筛选建立在关联表的精确匹配上（`document_id`、`section_anchor`、`type`）；对方是全文索引 + 标签，可跨内容命中。输入与目标都不同 |

### 无对应

| 本项目能力 | 说明 |
| --- | --- |
| 题目实体与三种题型 | 对方没有题目、选项、标准答案的概念 |
| 题目与文档/章节的双向关联 | 对方笔记之间可互相链接，但没有「题目 → 章节」这种跨实体、带锚点的结构化关联 |
| 做题巩固（阶段三规划） | 对方没有练习或复习机制 |

### 对方独有

| 类别 | 能力 |
| --- | --- |
| 数据安全 | 端到端加密同步、历史版本恢复、回收站 |
| 列表能力 | 多选与键盘多选、批量操作、多字段排序、可配置列 |
| 组织 | 可嵌套笔记本、标签多对多 |
| 输入 | Evernote `.enex` 导入（含资源与元数据）、Web Clipper |
| 平台 | Windows / Linux / macOS / Android / iOS 全覆盖，CLI 与便携版 |
| 扩展 | 插件与主题体系 |

未做总体优劣判断：对方是跨设备同步的通用笔记工具，本项目是单机「文档 + 题库」闭环，评价维度不重合。

### 形态对比

| 维度 | 本项目 | Joplin |
| --- | --- | --- |
| 部署 | 本地 FastAPI + Vite 双进程 | Electron 单应用 + 可选 Joplin Server |
| 前端框架 | Vue 3 + 手写 CSS 令牌 | React 19（桌面）/ React Native（移动） |
| 核心逻辑位置 | 后端 Python 服务 | `packages/lib` 中的 TypeScript，前后端共用 |
| 数据存放 | 单文件 SQLite | 本地 SQLite + 同步元数据 |

## 可借鉴方向

只指功能方向与产品形态，不参考 `packages/server` 下的专有实现；技术方案回到本项目现有依赖。

| 方向 | 可行性 | 说明 |
| --- | --- | --- |
| 回收站保留期提示 | 高 | 对方需用户手动清空，不自动清理。本项目按同样策略，管理视图的回收站为空态文案已说明「删除的文档会先放在这里」，但未在任何位置声明不自动清理 |
| 标签（多对多） | 中 | 需新增两张表与筛选 UI。`v1.md` 已把题目元数据与多级组织列为暂缓，标签属同一维度，建议题库落地后再评估 |
| 全文搜索 | 中 | SQLite FTS5 可用；`v1.md` 列为暂缓项，且需与章节锚点同步维护，本轮不做 |

软删除、列表多选批量与多字段排序本项目已具备，不列为待借鉴方向。

不建议照搬的部分：

- **同步与端到端加密**。对方为此维护同步目标适配、加密密钥派生与冲突解决。本项目 `DESIGN.md` 第 7 节明确不做并发冲突处理，单机场景引入同步只会增加状态面。
- **可嵌套笔记本**。`v1.md` 明确 V1 只做单级分类；改成树形会牵动分类删除策略（当前删分类转未分类）与前端导航结构。
- **插件体系**。本项目是自用工具，插件沙箱与 API 稳定性的维护成本远高于收益。

## 信息来源

- 定位、功能分组、导入与同步说明：https://raw.githubusercontent.com/laurent22/joplin/dev/README.md
- 根许可证（目录例外声明、商标、图标条款）：https://raw.githubusercontent.com/laurent22/joplin/dev/LICENSE
- 服务端独立许可：https://raw.githubusercontent.com/laurent22/joplin/dev/packages/server/LICENSE.md
- 仓库元数据：https://api.github.com/repos/laurent22/joplin
- 最新 Release 与产物清单：https://api.github.com/repos/laurent22/joplin/releases/latest
- 包结构：https://api.github.com/repos/laurent22/joplin/contents/packages
- 技术栈：https://raw.githubusercontent.com/laurent22/joplin/dev/packages/app-desktop/package.json、https://raw.githubusercontent.com/laurent22/joplin/dev/packages/app-mobile/package.json
- 笔记模型（`deleted_time`、`sortNotes`）：https://raw.githubusercontent.com/laurent22/joplin/dev/packages/lib/models/Note.ts
- 笔记本模型（`parent_id`、`deleted_time`）：https://raw.githubusercontent.com/laurent22/joplin/dev/packages/lib/models/Folder.ts
- 列表多选：https://raw.githubusercontent.com/laurent22/joplin/dev/packages/app-desktop/gui/NoteList/NoteList2.tsx
- 回收站清空命令：https://api.github.com/repos/laurent22/joplin/contents/packages/app-desktop/commands（`emptyTrash.ts`、`restoreNoteRevision.ts`）
- 本项目侧事实：`backend/src/qmark/modules/documents/models.py`、`backend/src/qmark/modules/documents/service.py`、`backend/src/qmark/modules/categories/models.py`、`backend/src/qmark/modules/links/models.py`、`docs/v1.md`、`docs/DESIGN.md`

未核实项：批量移动到笔记本、批量打标签的具体命令入口（只核实了多选状态数组与 `emptyTrash`）；`sqlite-vec` 的实际启用范围；UI 交互细节（未运行对方应用）。
