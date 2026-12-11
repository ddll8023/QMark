/** 后端响应模型：与 backend/src/qmark/modules 下各 schemas.py 对应，字段保持 snake_case，时间字段为 ISO 字符串。 */

/** 章节大纲条目，anchor 为源文标记中的 UUID。 */
export interface Heading {
  anchor: string
  level: number
  title: string
}

/** 分类（知识库）。 */
export interface Category {
  id: number
  name: string
  sort_order: number
  /** 系统内置分类不可重命名与删除，前端只作为范围入口展示。 */
  is_system: boolean
  created_at: string
  updated_at: string
  /** 未删除文档数，不含分组节点；列表页卡片展示。 */
  doc_count: number
  /** 该分类下文档的最近更新；空分类为 null。 */
  last_updated_at: string | null
}

/** 文档列表项：只含展示所需字段，不含正文与大纲数组。 */
export interface DocumentSummary {
  id: number
  category_id: number
  category_name: string | null
  /** 父文档标识；null 表示根层。 */
  parent_id: number | null
  sort_order: number
  /** 目录分组节点：无正文，只用于再分一层。 */
  is_group: boolean
  /** 未删除的直接子节点数，用于目录树的展开三角。 */
  child_count: number
  title: string
  excerpt: string
  word_count: number
  section_count: number
  deleted_at: string | null
  created_at: string
  updated_at: string
}

/** 文档详情：含正文与解析后的大纲。 */
export interface DocumentDetail {
  id: number
  category_id: number
  parent_id: number | null
  sort_order: number
  is_group: boolean
  title: string
  content: string
  excerpt: string
  word_count: number
  headings: Heading[]
  deleted_at: string | null
  created_at: string
  updated_at: string
}

/** 统一响应壳，code 为 0 表示成功。 */
export interface ApiEnvelope<T> {
  code: number
  message: string
  data: T
}

/** 导入成功的一篇文档，id 用于刷新列表后定位。 */
export interface ImportItem {
  id: number
  title: string
}

/** 未导入的单个文件：name 为原始文件名，reason 为可直接展示的原因。 */
export interface ImportIssue {
  name: string
  reason: string
}

/** 批量导入结果：三组互不重叠，用于汇总提示。 */
export interface ImportResult {
  imported: ImportItem[]
  skipped: ImportIssue[]
  failed: ImportIssue[]
}

/** 题型：单选 / 简答 / 概念与推导。 */
export type QuestionType = 'single_choice' | 'short_answer' | 'concept_derivation'

/** 单选选项，key 为 A/B/C…，answer 命中其中之一。 */
export interface QuestionOption {
  key: string
  content: string
}

/** 题目关联：文档 + 小标题锚点；锚点为空串表示只关联整篇。 */
export interface QuestionLink {
  document_id: number
  document_title: string
  category_id: number
  section_anchor: string
  section_title: string
  /** 文档已在回收站：只展示、不提供跳转。 */
  document_deleted: boolean
}

/** 题目列表项：不含答案与解析。 */
export interface QuestionSummary {
  id: number
  category_id: number
  category_name: string | null
  type: QuestionType
  stem: string
  links: QuestionLink[]
  /** 重要性评判：默认 0；出题加权用，权重为 max(1, 1 + importance)。 */
  importance: number
  /** 非空表示已归档待删除：关联文档全部进了回收站。 */
  archived_at: string | null
  created_at: string
  updated_at: string
}

/** 题目详情：含选项、答案与解析。 */
export interface QuestionDetail extends QuestionSummary {
  options: QuestionOption[]
  answer: string
  analysis: string
}

/** 题目分页：`total` 为命中总数，供算页数、题量与练习位置。 */
export interface QuestionPage {
  items: QuestionSummary[]
  total: number
  page: number
  page_size: number
}

/** 登录状态：initialized 决定显示设置页还是登录页，username 为空表示未登录。 */
export interface AuthStatus {
  initialized: boolean
  username: string | null
}
