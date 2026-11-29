# 题库与关联

模块标识：`question-bank`。返回 [项目结构](../项目结构文档.md)。

## 职责与入口

负责题目本体的 CRUD、JSON 单题录入与校验，以及题目到整篇文档或具体章节的双向关联与筛选。结果是可被文档/章节反向定位的题目集合。

入口为 `/api/questions/*` 与 `/api/links/*`（后端路由分别注册于 `backend/src/qmark/modules/questions/router.py` 与 `backend/src/qmark/modules/links/router.py`），前端当前通过知识库工作台右栏的关联题目面板展示；题库独立页面尚未实现。

不负责文档内容与大纲生成；文档自身的 CRUD、导入与锚点注入归 [知识库](knowledge-base.md)。

## 关键实现与协作

### 本模块实现

| 文件 | 职责 |
| :--- | :--- |
| `backend/src/qmark/modules/questions/enums.py` | `QuestionType` 题型枚举：单选、简答、概念/推导 |
| `backend/src/qmark/modules/questions/schemas.py` | `QuestionFields` 与 JSON 单题校验：题型枚举、单选选项数、key 唯一、答案归属 |
| `backend/src/qmark/modules/questions/service.py` | JSON 解析与错误提示、题目 CRUD、按分类/文档/章节/题型筛选 |
| `backend/src/qmark/modules/questions/router.py` | 题目路由，含 `import-json` |
| `backend/src/qmark/modules/links/enums.py` | `LinkScope` 关联粒度枚举：文档 / 章节 |
| `backend/src/qmark/modules/links/models.py` | 关联 ORM，四字段联合唯一约束；文档级锚点用空串占位 |
| `backend/src/qmark/modules/links/service.py` | 批量替换、章节锚点校验、按文档/题目清理、双向查询 |
| `backend/src/qmark/modules/links/router.py` | 关联路由 |
| `frontend/src/components/LinkedQuestionsPanel.vue` | 题目卡片、题型与关联标签、当前章节/整篇文档筛选 |

单选题由选项 key 判定答案；简答与概念/推导题的判分与答案展开属阶段三，当前仅存储参考答案与解析。

### 跨模块与公共能力

| 来源 | 使用入口 | 协作边界 |
| :--- | :--- | :--- |
| [知识库](knowledge-base.md) | 关联建立时读取文档 `headings_json` 校验锚点并拒绝回收站文档；彻底删除文档时被调用清理关联 | 只读文档状态，不修改文档内容 |
| [公共记录 · config-and-db](shared.md#config-and-db配置与数据库会话共享) | `get_db` / `Base` | 会话由请求依赖注入，事务由 Service 持有 |
| [公共记录 · response-and-errors](shared.md#response-and-errors响应壳与异常共享) | `success()` / `DomainError` / `ConflictError` | 路由统一响应壳，校验失败抛领域异常 |
| [公共记录 · frontend-infra](shared.md#frontend-infra前端共享设施共享) | `useLibrary` 的 `questions` 与 `questionScope` | 面板通过视图状态筛选，不自行拼接请求 |

## 关键链路

JSON 录入：请求体 `payload` 文本 → `json.loads()` 给出带行列的语法错误 → `QuestionFields.model_validate()` 校验题型与选项规则 → 在同一事务写入题目并调用关联服务建立目标 → 返回含关联列表的题目详情。

章节关联：`LinkTargetRequest` 要求 `section` 粒度必须带锚点 → 关联服务读取目标文档的 `headings_json`，校验锚点存在并回填章节标题快照 → 以 `(question_id, document_id, link_scope, section_anchor)` 唯一约束防重复绑定。

反向定位：题目卡片读取关联的 `section_anchor` → 前端跳转到对应文档并按锚点定位标题；锚点失效时按 v1.md 规则降级到文档顶部并提示。

## 状态与关键约束

| 状态／资源 | 权威维护位置 | 生命周期与约束 |
| :--- | :--- | :--- |
| 题目本体 | `questions` 表 | SQLite 持久化；删除题目时连同关联一起清理 |
| 题目-文档关联 | `question_document_links` 表 | 批量替换语义；移入回收站不清关联，彻底删除文档时清关联、保留题目 |
| 章节标题快照 | `section_title` 字段 | 建立关联时写入，仅用于展示与锚点失效兜底，不随文档标题自动更新 |
| 前端筛选范围 | `useLibrary.questionScope` | 内存状态；切换时重新请求题目列表 |

题目元数据（难度、标签、来源）、学习记录与做题交互均属 v1.md 的暂缓范围，不在本模块当前实现内。
