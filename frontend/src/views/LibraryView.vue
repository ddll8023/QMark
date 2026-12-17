<!-- 知识库视图：知识库列表页与目录工作台两态；选定知识库后进入「目录 + 正文 + 大纲/题目」（< 1024px 右栏转为滑出抽屉，< 768px 左栏转为滑出抽屉且精简工具条），切换文档前拦截未保存改动。由根组件常驻（切到题库时不卸载），active 为假时停用全局快捷键，refreshToken / homeToken 分别接收回收站变更与回首页信号，openTarget 接收题库跳回的目标（文档 + 小标题锚点）。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import CategoryDialog from '../components/CategoryDialog.vue'
import type { CategoryDraft } from '../components/CategoryDialog.vue'
import ContextMenu from '../components/ContextMenu.vue'
import type { ContextMenuItem } from '../components/ContextMenu.vue'
import DocumentDialog from '../components/DocumentDialog.vue'
import type { DocumentDialogTarget, DocumentMetaDraft, DocumentMoveDraft } from '../components/DocumentDialog.vue'
import DocumentEditor from '../components/DocumentEditor.vue'
import type { EditorMode } from '../components/DocumentEditor.vue'
import DocumentList from '../components/DocumentList.vue'
import LibraryListView from '../components/LibraryListView.vue'
import ExportDialog from '../components/ExportDialog.vue'
import OutlinePanel from '../components/OutlinePanel.vue'
import QuestionDialog from '../components/QuestionDialog.vue'
import type { QuestionPreset } from '../components/QuestionDialog.vue'
import QuestionPanel from '../components/QuestionPanel.vue'
import QuestionPreviewDialog from '../components/QuestionPreviewDialog.vue'
import QmButton from '../components/QmButton.vue'
import QmSegmented from '../components/QmSegmented.vue'
import QmTooltip from '../components/QmTooltip.vue'
import { createQuestion } from '../api/questions'
import type { QuestionPayload } from '../api/questions'
import type { Category, ImportResult } from '../api/types'
import { messageOf } from '../api/client'
import { requestConfirm } from '../composables/useConfirm'
import { useFileDrop } from '../composables/useFileDrop'
import { pushToast } from '../composables/useToast'
import { useLibrary } from '../composables/useLibrary'
import { useSettings } from '../composables/useSettings'
import { formatWords, relativeTime } from '../utils/format'
import { downloadMarkdown, markdownFileName, stripAnchors } from '../utils/markdownExport'

const EDITOR_MODE_OPTIONS: { value: EditorMode; label: string; id: string; controls: string }[] = [
  { value: 'live', label: '实时预览', id: 'qm-editor-mode-live', controls: 'qm-editor-mode-panel' },
  { value: 'source', label: '纯源码', id: 'qm-editor-mode-source', controls: 'qm-editor-mode-panel' },
  { value: 'read', label: '纯净阅读', id: 'qm-editor-mode-read', controls: 'qm-editor-mode-panel' },
]

const lib = useLibrary()
const { settings } = useSettings()

/** 从题库页点关联跳回时携带的目标：文档、所属知识库与要定位的小标题锚点。 */
interface OpenTarget {
  documentId: number
  categoryId: number
  anchor: string
  token: number
}

/**
 * active 为假时视图被顶部栏切到题库后隐藏，全局快捷键需停用；
 * refreshToken / homeToken 由根组件自增，分别表达「回收站已变更」与「点击了品牌回到列表」。
 */
const props = withDefaults(
  defineProps<{
    active?: boolean
    refreshToken?: number
    homeToken?: number
    openTarget?: OpenTarget | null
  }>(),
  { active: true, refreshToken: 0, homeToken: 0, openTarget: null },
)

/**
 * 阅读侧不再切走当前页：题库在独立标签页打开，深链参数由 App 启动时消费。
 * 用当前页同源同路径，只替换 query，部署在子路径时也成立。
 */
function openBankTab(id: number): void {
  const url = new URL(window.location.href)
  url.search = new URLSearchParams({ module: 'bank', question: String(id) }).toString()
  url.hash = ''
  window.open(url.toString(), '_blank', 'noopener')
}

const {
  categories,
  documents,
  tree,
  currentCategoryId,
  currentDocument,
  draft,
  title,
  activeAnchor,
  status,
  error,
  saving,
  importing,
  dirty,
  categoryName,
} = lib

// 打开方式取设置里的默认值；新建文档进入实时预览，题库跳回进入纯净阅读。
const defaultEditorMode = (): EditorMode => (settings.defaultMode === 'preview' ? 'read' : 'live')
const mode = ref<EditorMode>(defaultEditorMode())
const showLineNumbers = ref(true)
const focusMode = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const folderInput = ref<HTMLInputElement | null>(null)
/** 导出弹窗：只承载「保留章节锚点」一项选择，正文取编辑区当前内容。 */
const exportOpen = ref(false)
/** 弹窗里预告的文件名与真正下载时同源，避免两处各算一遍出现偏差。 */
const exportFileName = computed<string>(() => markdownFileName(title.value))

/** 打开导出弹窗：入口是目录行尾「⋯」菜单，这里再挡一次切换文档时的异步落空。 */
function openExport(): void {
  if (!currentDocument.value) return
  exportOpen.value = true
}

/**
 * 行尾「⋯」菜单导出：被点的行不一定是当前打开的那篇。
 * 已打开则直接弹窗；否则复用 pickDocument 切过去（含未保存改动询问、窄屏收抽屉），再走同一套正文口径。
 */
async function exportFromMenu(doc: DocumentDialogTarget): Promise<void> {
  if (doc.is_group) return
  if (currentDocument.value?.id !== doc.id) {
    await pickDocument(doc.id)
    if (currentDocument.value?.id !== doc.id) return
  }
  openExport()
}

/**
 * 导出当前文档为 .md。
 *
 * 锚点默认剔除——外部工具读不懂那行注释；只有在勾选时才原样带出，供导回 QMark 时
 * 保住章节身份与题目关联。内容取 draft 而非落库版本，用户看到的即导出的。
 */
function exportDocument(keepAnchors: boolean): void {
  const body = keepAnchors ? draft.value : stripAnchors(draft.value)
  const name = downloadMarkdown(title.value, body)
  exportOpen.value = false
  pushToast({ message: `已导出 ${name}`, duration: 2400 })
}
/** 导入来源：单次多选文件，或整个笔记目录。 */
type ImportSource = 'files' | 'folder'

/** 已打开的知识库标识跨刷新保留；列表页与工作台由它是否为空区分。 */
const OPEN_KEY = 'qmark.openCategory'

/** currentCategoryId 为 null 即处于知识库列表页。 */
const viewing = computed<boolean>(() => currentCategoryId.value !== null)

type MenuKind = 'document' | 'category' | 'create'

/** 右键菜单状态：kind 决定菜单项，doc / category 分别承载被操作对象。 */
const menuState = reactive({
  open: false,
  x: 0,
  y: 0,
  kind: null as MenuKind | null,
  doc: null as DocumentDialogTarget | null,
  category: null as Category | null,
})

const menuItems = computed<ContextMenuItem[]>(() => {
  if (menuState.kind === 'document') {
    const isGroup = menuState.doc?.is_group === true
    /** 分组没有正文，不提供导出项。 */
    const exportItem: ContextMenuItem[] = isGroup ? [] : [{ key: 'export', label: '导出 Markdown…' }]
    return [
      { key: 'edit', label: '编辑…' },
      ...exportItem,
      { key: 'new-group', label: '新建子分组' },
      { key: 'new-child', label: '新建子文档' },
      { key: 'move-sibling', label: '移动到同级…' },
      { key: 'move-child', label: '移动到子级…' },
      { separator: true },
      { key: 'move-up', label: '上移' },
      { key: 'move-down', label: '下移' },
      { separator: true },
      { key: 'delete', label: isGroup ? '删除分组' : '删除', danger: true },
    ]
  }
  if (menuState.kind === 'category') {
    return [
      { key: 'edit', label: '编辑…' },
      { separator: true },
      { key: 'delete', label: '删除知识库', danger: true },
    ]
  }
  if (menuState.kind === 'create') {
    return [
      { key: 'create-document', label: '新建文档' },
      { key: 'create-group', label: '新建分组' },
      { separator: true },
      { key: 'import-files', label: '导入 Markdown…' },
      { key: 'import-folder', label: '导入文件夹…' },
    ]
  }
  return []
})

const docDialog = ref<DocumentDialogTarget | null>(null)
const moveMode = ref(false)
const categoryDialog = ref<CategoryDraft | null>(null)
const dialogSaving = ref(false)
const docDialogError = ref<string | null>(null)
const categoryDialogError = ref<string | null>(null)

const LEFT_DRAWER_AT = 768
const RIGHT_DRAWER_AT = 1024
// 大纲在 < 1280px 默认收起；列表页不使用大纲状态。
const OUTLINE_HIDE_AT = 1280
const viewportWidth = ref(window.innerWidth)
const isMobile = computed(() => viewportWidth.value < LEFT_DRAWER_AT)
const isRightDrawer = computed(() => viewportWidth.value < RIGHT_DRAWER_AT)
const leftOpen = ref(window.innerWidth >= LEFT_DRAWER_AT)
const outlineOpen = ref(window.innerWidth >= OUTLINE_HIDE_AT)
const drawerBackdropOpen = computed(
  () => !focusMode.value && ((isMobile.value && leftOpen.value) || (isRightDrawer.value && outlineOpen.value)),
)

/** 右栏两页签：大纲与题目共用同一列宽，切换不改变正文区。 */
const rightTab = ref<'outline' | 'questions'>('outline')
/** 题目面板的重拉信号：阅读侧建题成功后自增，保存正文后也自增（小节标题快照已由后端回写）。 */
const questionToken = ref(0)
const questionDialogOpen = ref(false)
const questionPreset = ref<QuestionPreset | null>(null)
/** 阅读侧就地看题：非空时挂载预览弹窗，关闭即置空。 */
const previewQuestionId = ref<number | null>(null)
const questionSaving = ref(false)
const questionError = ref<string | null>(null)

/** 当前小节标题：建题时写入关联快照，也用于题目面板的范围提示。 */
const activeTitle = computed<string>(() => {
  if (!activeAnchor.value) return ''
  return currentDocument.value?.headings.find((item) => item.anchor === activeAnchor.value)?.title ?? ''
})

const listScope = computed<string>(() => {
  if (currentCategoryId.value === null) return '知识库'
  return categories.value.find((item) => item.id === currentCategoryId.value)?.name || '知识库'
})

const listEmptyHint = computed<string>(() =>
  currentCategoryId.value === null
    ? '还没有文档，可将 .md 文件拖入导入'
    : '该知识库下暂无文档，可将 .md 文件拖入导入',
)

const saveLabel = computed<string>(() => {
  if (saving.value) return '保存中…'
  return dirty.value ? '有未保存修改' : '已保存'
})

function rememberCategory(id: number): void {
  try {
    localStorage.setItem(OPEN_KEY, String(id))
  } catch {
    // 存储不可用时只影响下次启动的落点
  }
}

function forgetCategory(): void {
  try {
    localStorage.removeItem(OPEN_KEY)
  } catch {
    // 同上
  }
}

/** 首屏：拉分类后回到上次打开的知识库；失效或未记录时停在列表页。 */
async function loadInitial(): Promise<void> {
  await lib.loadCategories()
  let saved: number | null = null
  try {
    const raw = Number(localStorage.getItem(OPEN_KEY))
    saved = Number.isFinite(raw) && raw > 0 ? raw : null
  } catch {
    saved = null
  }
  if (saved === null || !categories.value.some((item) => item.id === saved)) return
  await lib.loadDocuments(saved)
  if (documents.value.length) {
    mode.value = defaultEditorMode()
    await lib.selectDocument(documents.value[0].id)
  }
}

/** 切换文档或知识库前，若存在未保存改动则先询问。 */
async function guardDiscard(): Promise<boolean> {
  if (!dirty.value) return true
  return requestConfirm({
    title: '放弃未保存的修改？',
    description: `「${title.value}」有改动尚未保存。选择“取消”可留在当前文档并按 ⌘S 保存。`,
    confirmLabel: '放弃修改',
    danger: true,
  })
}

async function pickDocument(id: number): Promise<void> {
  if (id === currentDocument.value?.id) {
    if (isMobile.value) leftOpen.value = false
    return
  }
  if (!(await guardDiscard())) return
  mode.value = defaultEditorMode()
  await lib.selectDocument(id)
  if (isMobile.value) leftOpen.value = false
}

/** 换知识库或回到列表页时清空正文区，避免旧文档残留在新目录下。 */
function clearEditor(): void {
  currentDocument.value = null
  draft.value = ''
  title.value = ''
}

/** 进入某个知识库：加载其目录并选中首篇文档。 */
async function openCategory(id: number): Promise<void> {
  if (!(await guardDiscard())) return
  clearEditor()
  rememberCategory(id)
  await lib.loadDocuments(id)
  if (documents.value.length) {
    mode.value = defaultEditorMode()
    await lib.selectDocument(documents.value[0].id)
  }
}

/** 回到知识库列表页：清空目录与正文，列表页不保留打开状态。 */
async function goBackToList(): Promise<void> {
  if (!(await guardDiscard())) return
  forgetCategory()
  clearEditor()
  documents.value = []
  currentCategoryId.value = null
}

/**
 * 回收站恢复或彻底删除后同步可见数据：分类计数与当前目录都要重拉。
 * 有未保存改动时不重拉，避免把草稿对应的列表项换成服务端旧版本；改动保存后回到正常同步。
 */
async function refreshFromTrash(): Promise<void> {
  if (dirty.value) return
  await lib.loadCategories()
  if (currentCategoryId.value !== null) await lib.loadDocuments(currentCategoryId.value)
}

watch(() => props.refreshToken, () => { void refreshFromTrash() })

// 点品牌回到列表页：已在列表页时不做任何事，工作台内未保存改动仍走 goBackToList 的确认。
watch(() => props.homeToken, () => { if (viewing.value) void goBackToList() })

async function save(): Promise<void> {
  const ok = await lib.saveDocument()
  if (ok) {
    // 保存可能改了小标题名字，后端已回写关联快照，题目面板需重拉才能显示新标题。
    questionToken.value += 1
    pushToast({ message: '已保存', duration: 2200 })
  }
}

/** 删除知识库：其下文档移入暂存箱；删除当前知识库时由 store 置空范围，视图退回列表页。 */
async function removeCategory(id: number): Promise<boolean> {
  const target = categories.value.find((item) => item.id === id)
  const confirmed = await requestConfirm({
    title: `删除知识库「${target?.name || ''}」？`,
    description: '该知识库下的文档会移入暂存箱，文档本身不删除；知识库无法恢复。',
    confirmLabel: '删除知识库',
    danger: true,
  })
  if (!confirmed) return false
  if (currentCategoryId.value === id && dirty.value) {
    const discard = await requestConfirm({
      title: '同时放弃未保存的修改？',
      description: `「${title.value}」的改动会随视图退回列表页而丢失。`,
      confirmLabel: '放弃修改',
      danger: true,
    })
    if (!discard) return false
  }
  const ok = await lib.deleteCategory(id)
  if (ok) forgetCategory()
  return ok
}

function openDocumentMenu(doc: DocumentDialogTarget, event: MouseEvent): void {
  menuState.open = true
  menuState.kind = 'document'
  menuState.doc = doc
  menuState.category = null
  menuState.x = event.clientX
  menuState.y = event.clientY
}

function openCategoryMenu(category: Category, event: MouseEvent): void {
  menuState.open = true
  menuState.kind = 'category'
  menuState.doc = null
  menuState.category = category
  menuState.x = event.clientX
  menuState.y = event.clientY
}

function closeMenu(): void {
  menuState.open = false
  menuState.kind = null
  menuState.doc = null
  menuState.category = null
}

/** 「＋」在按钮位置展开新建与导入入口，导入期间不再弹出。 */
function openCreateMenu(event: MouseEvent): void {
  if (importing.value) return
  menuState.open = true
  menuState.kind = 'create'
  menuState.doc = null
  menuState.category = null
  menuState.x = event.clientX
  menuState.y = event.clientY
}

/** 菜单只分发动作，编辑与删除都交给弹窗处理。 */
function onMenuSelect(key: string): void {
  const { kind, doc, category } = menuState
  closeMenu()
  if (kind === 'create') {
    if (key === 'create-document') createDocument()
    else if (key === 'create-group') createGroup(null)
    else if (key === 'import-files') triggerImport('files')
    else if (key === 'import-folder') triggerImport('folder')
    return
  }
  if (key === 'export') {
    if (kind === 'document' && doc) void exportFromMenu(doc)
    return
  }
  if (key === 'edit') {
    if (kind === 'document' && doc) openDocumentDialog(doc)
    else if (kind === 'category' && category) openCategoryDialog(category)
    return
  }
  if (key === 'new-group') {
    if (kind === 'document' && doc) createGroup(doc.id)
    return
  }
  if (key === 'new-child') {
    if (kind === 'document' && doc) createChild(doc.id)
    return
  }
  if (key === 'move-sibling' || key === 'move-child') {
    if (kind === 'document' && doc) openMoveDialog(doc, key === 'move-child' ? 'child' : 'sibling')
    return
  }
  if (key === 'move-up' || key === 'move-down') {
    if (kind === 'document' && doc) shiftDocument(doc.id, key === 'move-up' ? -1 : 1)
    return
  }
  if (key === 'delete') {
    if (kind === 'document' && doc) removeDocument(doc)
    else if (kind === 'category' && category) removeCategory(category.id)
  }
}

function openDocumentDialog(doc: DocumentDialogTarget): void {
  docDialogError.value = null
  moveMode.value = false
  docDialog.value = doc
}

function openMoveDialog(doc: DocumentDialogTarget, position: 'sibling' | 'child'): void {
  docDialogError.value = null
  moveMode.value = true
  docDialog.value = doc
}

async function createChild(parentId: number): Promise<void> {
  if (!(await guardDiscard())) return
  const created = await lib.createChildDocument(parentId)
  if (created) mode.value = 'live'
}

/** 新建分组后直接打开属性弹窗改名，避免留下一个「新建分组」占位。 */
async function createGroup(parentId: number | null): Promise<void> {
  if (!(await guardDiscard())) return
  const created = await lib.createGroup(parentId)
  if (!created) return
  openDocumentDialog(created)
}

async function shiftDocument(id: number, direction: -1 | 1): Promise<void> {
  if (!(await guardDiscard())) return
  await lib.shiftDocument(id, direction)
}

/** 拖拽排序：一次提交目标父级与完整同级顺序，后端事务内重写 sort_order。 */
async function handleReorder(payload: { id: number; parentId: number | null; orderedIds: number[] }): Promise<void> {
  await lib.reorderDocument(payload.id, payload.parentId, payload.orderedIds)
}

function openCategoryDialog(category: Category): void {
  categoryDialogError.value = null
  categoryDialog.value = { id: category.id, name: category.name }
}

function openCreateCategory(): void {
  categoryDialogError.value = null
  categoryDialog.value = { id: null, name: '' }
}

async function submitCategoryDialog(name: string): Promise<void> {
  const target = categoryDialog.value
  if (!target) return
  dialogSaving.value = true
  categoryDialogError.value = null
  const ok = target.id === null ? await lib.createCategory(name) : await lib.renameCategory(target.id, name)
  dialogSaving.value = false
  if (!ok) {
    categoryDialogError.value = lib.error.value || '保存失败'
    return
  }
  categoryDialog.value = null
}

async function deleteCategoryFromDialog(): Promise<void> {
  const target = categoryDialog.value
  if (!target?.id) return
  categoryDialog.value = null
  await removeCategory(target.id)
}

/** 保存文档属性：标题、分类与上级文档一次提交，移出当前目录时清空正文区。 */
async function submitDocumentDialog(payload: DocumentMetaDraft): Promise<void> {
  const target = docDialog.value
  if (!target) return
  const isCurrent = currentDocument.value?.id === target.id
  const leavingScope = currentCategoryId.value !== null && payload.categoryId !== currentCategoryId.value
  if (leavingScope && isCurrent && dirty.value) {
    const discard = await requestConfirm({
      title: '放弃未保存的修改？',
      description: '文档移动后会离开当前知识库，编辑器里未保存的改动将丢失。',
      confirmLabel: '放弃修改',
      danger: true,
    })
    if (!discard) return
  }
  dialogSaving.value = true
  docDialogError.value = null
  const data = await lib.updateDocumentMeta(target.id, payload)
  dialogSaving.value = false
  if (!data) {
    docDialogError.value = lib.error.value || '保存失败'
    return
  }
  if (isCurrent && leavingScope) {
    currentDocument.value = null
    draft.value = ''
    title.value = ''
  } else if (isCurrent) {
    title.value = data.title
  }
  docDialog.value = null
  pushToast({ message: target.is_group ? '分组已更新' : '文档已更新', duration: 1800 })
}

/** 移动文档：目标与位置由弹窗选定，成功后重拉目录。 */
async function submitMoveDialog({ targetId, position }: DocumentMoveDraft): Promise<void> {
  const target = docDialog.value
  if (!target) return
  if (target.id === currentDocument.value?.id && dirty.value) {
    const discard = await requestConfirm({
      title: '放弃未保存的修改？',
      description: '文档移动后编辑器里未保存的改动将丢失。',
      confirmLabel: '放弃修改',
      danger: true,
    })
    if (!discard) return
  }
  dialogSaving.value = true
  docDialogError.value = null
  const ok = await lib.moveDocument(target.id, targetId, position)
  dialogSaving.value = false
  if (!ok) {
    docDialogError.value = lib.error.value || '移动失败'
    return
  }
  docDialog.value = null
  pushToast({ message: '已移动', duration: 1800 })
}

/**
 * 删除文档或分组：一律先确认，确认后仍是软删并保留轻提示「撤销」。
 * 带子项的删除有额外代价——子节点会上提到上一级，撤销只恢复该节点本身、不会放回它们，
 * 文案里必须写明，避免用户把「撤销」理解成完整回滚。
 */
async function removeDocument(doc: DocumentDialogTarget): Promise<void> {
  const isCurrent = currentDocument.value?.id === doc.id
  if (isCurrent && dirty.value) {
    const discard = await requestConfirm({
      title: '放弃未保存的修改？',
      description: `「${title.value}」有改动尚未保存，删除后正文将随文档移入回收站。`,
      confirmLabel: '放弃修改',
      danger: true,
    })
    if (!discard) return
  }
  const childCount = documents.value.find((item) => item.id === doc.id)?.child_count ?? 0
  const parts: string[] = []
  if (childCount > 0) {
    parts.push(`其中 ${childCount} 个项目会上提到上一级，撤销只恢复${doc.is_group ? '分组' : '文档'}本身，不会放回它们。`)
  } else {
    parts.push(doc.is_group ? '分组会被删掉，分组本身不承载正文。' : '文档会移入回收站。')
  }
  if (childCount === 0) parts.push('确认后仍可从轻提示撤销。')
  const confirmed = await requestConfirm({
    title: doc.is_group ? `删除分组「${doc.title}」？` : `删除「${doc.title}」？`,
    description: parts.join(''),
    confirmLabel: doc.is_group ? '删除分组' : '删除',
    danger: true,
  })
  if (!confirmed) return
  const ok = await lib.deleteDocument(doc.id)
  if (!ok) return
  docDialog.value = null
  pushToast({
    message: doc.is_group ? `已删除分组「${doc.title}」` : `已移入回收站「${doc.title}」`,
    actionLabel: '撤销',
    duration: 6000,
    onAction: () => {
      lib.restoreDocument(doc.id)
    },
  })
}

function deleteDocumentFromDialog(): void {
  const target = docDialog.value
  if (!target) return
  docDialog.value = null
  removeDocument(target)
}

function toggleLeft(): void {
  if (focusMode.value) focusMode.value = false
  const next = !leftOpen.value
  leftOpen.value = next
  if (next && isMobile.value) outlineOpen.value = false
}

function toggleOutline(): void {
  if (focusMode.value) focusMode.value = false
  const next = !outlineOpen.value
  outlineOpen.value = next
  if (next && isMobile.value) leftOpen.value = false
}

function closeDrawers(): void {
  if (isMobile.value) leftOpen.value = false
  if (isRightDrawer.value) outlineOpen.value = false
}

function toggleFocus(): void {
  focusMode.value = !focusMode.value
}

function cycleMode(): void {
  const order: EditorMode[] = ['live', 'source', 'read']
  mode.value = order[(order.indexOf(mode.value) + 1) % order.length]
}

const draftLineCount = computed<number>(() => (draft.value ? draft.value.split('\n').length : 1))

/**
 * 文档标题用随内容增高的 textarea 承载：单行 input 在窄屏会把超长标题横向切掉且无省略号，
 * 高度按 scrollHeight 重算，Enter 只失焦不插入换行。
 */
const titleField = ref<HTMLTextAreaElement | null>(null)

function fitTitleField(): void {
  const el = titleField.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${el.scrollHeight}px`
}

function onTitleKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Enter') return
  event.preventDefault()
  ;(event.target as HTMLTextAreaElement).blur()
}

// 换文档与标题被服务端回填都要重算高度，首次挂载由 immediate 兜住。
watch([title, () => currentDocument.value?.id], () => { void nextTick(fitTitleField) }, { immediate: true })

async function createDocument(): Promise<void> {
  if (!(await guardDiscard())) return
  const created = await lib.createNewDocument()
  if (created) mode.value = 'live'
}

function triggerImport(source: ImportSource): void {
  if (source === 'folder') folderInput.value?.click()
  else fileInput.value?.click()
}

/** 目录模式按相对路径剔除隐藏目录（.obsidian、.git 等），避免把配置一并导入。 */
function collectFiles(input: HTMLInputElement, source: ImportSource): File[] {
  const files = [...(input.files ?? [])]
  if (source === 'files') return files
  return files.filter(
    (file) => !file.webkitRelativePath.split('/').some((segment) => segment.startsWith('.')),
  )
}

/** 汇总提示只给出数量与首个失败原因，避免轻提示被长列表撑开。 */
function importSummary(result: ImportResult): string {
  const parts: string[] = []
  if (result.imported.length) parts.push(`已导入 ${result.imported.length} 篇`)
  if (result.skipped.length) parts.push(`跳过 ${result.skipped.length} 个`)
  if (result.failed.length) parts.push(`失败 ${result.failed.length} 篇`)
  const head = parts.join(' · ') || '没有可导入的文件'
  const first = result.failed[0] ?? result.skipped[0]
  return first ? `${head}（${first.name}：${first.reason}）` : head
}

/** 选择与拖放共用的导入流程：先确认未保存改动，再提交并汇总提示。 */
async function runImport(files: File[]): Promise<void> {
  if (!files.length) return
  if (!(await guardDiscard())) return
  const result = await lib.importFiles(files)
  if (result) pushToast({ message: importSummary(result), duration: 3200 })
}

async function onFileChange(event: Event, source: ImportSource): Promise<void> {
  const input = event.target as HTMLInputElement
  // 先清空取值，重复选择同一批文件时仍会触发一次 change。
  const files = collectFiles(input, source)
  input.value = ''
  await runImport(files)
}

// 落点限定在文档区（目录 + 正文 + 大纲），列表页不参与拖放。
const docsArea = ref<HTMLElement | null>(null)
const { dragging: dropActive } = useFileDrop({
  target: docsArea,
  onFiles: runImport,
  isBusy: () => importing.value,
})

// 点击大纲触发的平滑滚动期间，滚动观测会经过中间章节，短暂锁定避免高亮跳变。
let scrollLockUntil = 0

/** 大纲跳转请求：编辑与预览两个视图的定位方式不同，统一交给正文组件换算。 */
const scrollTarget = ref<{ anchor: string; token: number } | null>(null)
/** 自增序号而非时间戳：连点同一章节也必须触发一次新的定位。 */
let scrollToken = 0

async function navigate(anchor: string): Promise<void> {
  scrollLockUntil = Date.now() + 600
  scrollToken += 1
  scrollTarget.value = { anchor, token: scrollToken }
  await lib.setActiveAnchor(anchor)
  if (isRightDrawer.value) outlineOpen.value = false
}

/**
 * 从题库跳回原文：先切到目标知识库，再选中文档并定位小标题。
 * 锚点在最新源文里不存在时只停在文档顶部，不阻塞阅读。
 */
async function openFromQuestion(target: OpenTarget): Promise<void> {
  if (!(await guardDiscard())) return
  if (currentCategoryId.value !== target.categoryId) {
    clearEditor()
    rememberCategory(target.categoryId)
    await lib.loadDocuments(target.categoryId)
  }
  await lib.selectDocument(target.documentId)
  mode.value = 'read'
  rightTab.value = 'questions'
  if (isMobile.value) leftOpen.value = false
  if (isRightDrawer.value) outlineOpen.value = false
  if (!target.anchor) return
  scrollLockUntil = Date.now() + 600
  lib.setActiveAnchor(target.anchor)
  await scrollToAnchor(target.anchor)
}

/** 预览渲染是异步的：标题的 id 在渲染后的 nextTick 才写入，这里按短间隔重试几次。 */
async function scrollToAnchor(anchor: string): Promise<void> {
  for (let attempt = 0; attempt < 6; attempt += 1) {
    await nextTick()
    const element = document.getElementById(anchor)
    if (element) {
      element.scrollIntoView({ behavior: 'smooth', block: 'start' })
      return
    }
    await new Promise((resolve) => window.setTimeout(resolve, 60))
  }
}

watch(() => props.openTarget, (target) => { if (target) void openFromQuestion(target) })

/** 阅读侧建题：把当前文档与当前小节作为关联面板的初始值，保存后刷新题目面板。 */
function openQuestionFromPanel(preset: QuestionPreset): void {
  questionError.value = null
  questionPreset.value = preset
  questionDialogOpen.value = true
}

/** 预览里要作答或编辑：关闭弹窗，题库另开标签页，当前阅读位置保留。 */
function openBankFromPreview(id: number): void {
  previewQuestionId.value = null
  openBankTab(id)
}

async function submitQuestion(payload: QuestionPayload): Promise<void> {
  questionSaving.value = true
  questionError.value = null
  try {
    await createQuestion(payload)
    questionDialogOpen.value = false
    questionToken.value += 1
    pushToast({ message: '题目已创建', duration: 1800 })
  } catch (cause) {
    questionError.value = messageOf(cause, '保存失败')
  } finally {
    questionSaving.value = false
  }
}

/** 预览滚动同步大纲高亮。 */
async function syncVisibleAnchor(anchor: string): Promise<void> {
  if (!anchor || Date.now() < scrollLockUntil) return
  if (anchor === activeAnchor.value) return
  await lib.setActiveAnchor(anchor)
}

function onKeydown(event: KeyboardEvent): void {
  if (!props.active) return
  if (event.key === 'Escape' && drawerBackdropOpen.value) {
    closeDrawers()
    return
  }
  if (!(event.metaKey || event.ctrlKey)) return
  const key = event.key.toLowerCase()
  if (key === 's') {
    event.preventDefault()
    if (currentDocument.value && !saving.value) save()
  } else if (key === 'e') {
    event.preventDefault()
    if (currentDocument.value) cycleMode()
  } else if (event.key === '\\') {
    event.preventDefault()
    if (currentDocument.value) toggleFocus()
  }
}

function onBeforeUnload(event: BeforeUnloadEvent): void {
  if (!dirty.value) return
  event.preventDefault()
  event.returnValue = ''
}

/** 窗口变窄时收起侧栏与大纲；变宽不自动展开，尊重用户的显式开关。 */
function onResize(): void {
  const prevWidth = viewportWidth.value
  viewportWidth.value = window.innerWidth
  if (prevWidth >= LEFT_DRAWER_AT && viewportWidth.value < LEFT_DRAWER_AT) leftOpen.value = false
  if (viewportWidth.value < OUTLINE_HIDE_AT) outlineOpen.value = false
}

onMounted(() => {
  // webkitdirectory 不在 Vue 的 input 属性类型内，运行时挂载以免模板类型检查报错。
  folderInput.value?.setAttribute('webkitdirectory', '')
  loadInitial()
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('beforeunload', onBeforeUnload)
  window.addEventListener('resize', onResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('beforeunload', onBeforeUnload)
  window.removeEventListener('resize', onResize)
})
</script>

<template>
  <div class="qm-workspace">
    <!-- 列表页：先选知识库；进入后由 currentCategoryId 决定渲染工作台。 -->
    <LibraryListView
      v-if="!viewing"
      :categories="categories"
      :busy="importing"
      @open="openCategory"
      @create="openCreateCategory"
      @context-menu="(payload) => openCategoryMenu(payload.category, payload.event)"
    />

    <!-- 工作台：目录、正文与大纲同一容器，拖拽遮罩只覆盖这里。 -->
    <div v-else ref="docsArea" class="qm-docs-area" :class="{ 'is-focus': focusMode }">
      <DocumentList
        :class="{ 'is-collapsed': !leftOpen || focusMode }"
        :aria-hidden="!leftOpen || focusMode"
        :inert="!leftOpen || focusMode"
        :tree="tree"
        :current-document-id="currentDocument?.id ?? null"
        :category-name="listScope"
        :empty-hint="listEmptyHint"
        :busy="importing"
        backable
        @select-document="pickDocument"
        @create-menu="openCreateMenu"
        @context-menu="(payload) => openDocumentMenu(payload.doc, payload.event)"
        @reorder="handleReorder"
        @back="goBackToList"
      />

      <div v-if="drawerBackdropOpen" class="qm-drawer-backdrop" aria-hidden="true" @click="closeDrawers"></div>

      <main class="qm-main">
        <div class="qm-toolbar-wrap">
          <div class="qm-toolbar">
            <QmTooltip :text="leftOpen && !focusMode ? '收起目录' : '展开目录'" placement="bottom">
              <QmButton
                icon-only
                :class="{ 'is-on': leftOpen && !focusMode }"
                :aria-label="leftOpen && !focusMode ? '收起目录' : '展开目录'"
                :aria-pressed="leftOpen && !focusMode"
                @click="toggleLeft"
              >
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                  <rect x="2.2" y="2.8" width="11.6" height="10.4" rx="1.8" />
                  <path d="M6 2.8v10.4" />
                </svg>
              </QmButton>
            </QmTooltip>
            <!-- 窄屏收回三个模式标签的限定词，让目录 / 模式 / 大纲 / 状态 / 保存压回一行；桌面文案不变 -->
            <QmSegmented
              :model-value="mode"
              :options="EDITOR_MODE_OPTIONS"
              mode="tabs"
              label="编辑与阅读模式"
              id="qm-editor-mode-tabs"
              density="compact"
              shape="capsule"
              fit="content"
              @update:model-value="mode = $event"
            >
              <template #option="{ option }">
                <template v-if="option.value === 'live'"><span class="qm-hide-mobile">实时</span>预览</template>
                <template v-else-if="option.value === 'source'"><span class="qm-hide-mobile">纯</span>源码</template>
                <template v-else><span class="qm-hide-mobile">纯净</span>阅读</template>
              </template>
            </QmSegmented>
            <span class="qm-spacer"></span>
            <span v-if="error" class="qm-error-inline" role="alert">{{ error }}</span>
            <span v-else class="qm-save-state" :data-state="saving ? 'saving' : dirty ? 'dirty' : 'saved'">{{ saveLabel }}</span>
            <QmButton v-if="mode !== 'read'" class="qm-hide-mobile" :class="{ 'is-on': showLineNumbers }" :aria-pressed="showLineNumbers" @click="showLineNumbers = !showLineNumbers">行号</QmButton>
            <QmButton class="qm-hide-mobile" :class="{ 'is-on': focusMode }" :aria-pressed="focusMode" @click="toggleFocus">专注</QmButton>
            <QmTooltip :text="outlineOpen && !focusMode ? '收起大纲' : '展开大纲'" placement="bottom">
              <QmButton
                icon-only
                :class="{ 'is-on': outlineOpen && !focusMode }"
                :aria-label="outlineOpen && !focusMode ? '收起大纲' : '展开大纲'"
                :aria-pressed="outlineOpen && !focusMode"
                @click="toggleOutline"
              >
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                  <rect x="2.2" y="2.8" width="11.6" height="10.4" rx="1.8" />
                  <path d="M10 2.8v10.4" />
                </svg>
              </QmButton>
            </QmTooltip>
            <QmButton variant="primary" :loading="saving" :disabled="!currentDocument" @click="save">保存</QmButton>
            <input ref="fileInput" type="file" accept=".md" multiple class="qm-sr-only" aria-label="选择 Markdown 文件" @change="onFileChange($event, 'files')" />
            <input ref="folderInput" type="file" multiple class="qm-sr-only" aria-label="选择笔记文件夹" @change="onFileChange($event, 'folder')" />
          </div>
        </div>

        <div
          v-if="currentDocument"
          id="qm-editor-mode-panel"
          class="qm-stage"
          role="tabpanel"
          :aria-labelledby="mode === 'live' ? 'qm-editor-mode-live' : mode === 'source' ? 'qm-editor-mode-source' : 'qm-editor-mode-read'"
        >
          <div class="qm-sheet">
            <div class="qm-doc-head">
              <div class="qm-doc-kicker">
                <span class="qm-doc-kicker-tag">{{ categoryName }}</span>
                <span>{{ relativeTime(currentDocument.updated_at) }}更新</span>
              </div>
              <textarea
                ref="titleField"
                v-model="title"
                class="qm-doc-title-input"
                rows="1"
                aria-label="文档标题"
                spellcheck="false"
                @input="fitTitleField"
                @keydown="onTitleKeydown"
              ></textarea>
              <div class="qm-doc-meta">
                <span class="qm-meta-pill">{{ draftLineCount }} 行</span>
                <span class="qm-meta-pill">{{ formatWords(currentDocument.word_count) }}</span>
                <span class="qm-meta-pill">{{ currentDocument.headings.length }} 节</span>
              </div>
            </div>

            <DocumentEditor
              v-model="draft"
              :headings="currentDocument.headings"
              :mode="mode"
              :show-line-numbers="showLineNumbers"
              :focus="scrollTarget"
              @navigate="navigate"
              @visible-anchor="syncVisibleAnchor"
            />
          </div>
        </div>
        <p
          v-else-if="status === 'loading'"
          id="qm-editor-mode-panel"
          class="qm-empty"
          role="tabpanel"
          :aria-labelledby="mode === 'live' ? 'qm-editor-mode-live' : mode === 'source' ? 'qm-editor-mode-source' : 'qm-editor-mode-read'"
        >加载中…</p>
        <div
          v-else
          id="qm-editor-mode-panel"
          class="qm-empty qm-empty-stack"
          role="tabpanel"
          :aria-labelledby="mode === 'live' ? 'qm-editor-mode-live' : mode === 'source' ? 'qm-editor-mode-source' : 'qm-editor-mode-read'"
        >
          <span>选择或新建一篇文档开始</span>
          <QmButton v-if="!leftOpen" @click="toggleLeft">打开目录</QmButton>
        </div>
      </main>

      <aside
        class="qm-right"
        :class="{ 'is-collapsed': !outlineOpen || focusMode }"
        :aria-hidden="!outlineOpen || focusMode"
        :inert="!outlineOpen || focusMode"
        aria-label="阅读辅助"
      >
        <div class="qm-right-tabs" role="tablist" aria-label="阅读辅助页签">
          <button
            type="button"
            id="qm-right-tab-outline"
            role="tab"
            class="qm-right-tab"
            :class="{ active: rightTab === 'outline' }"
            :aria-selected="rightTab === 'outline'"
            aria-controls="qm-right-panel-outline"
            @click="rightTab = 'outline'"
          >大纲</button>
          <button
            type="button"
            id="qm-right-tab-questions"
            role="tab"
            class="qm-right-tab"
            :class="{ active: rightTab === 'questions' }"
            :aria-selected="rightTab === 'questions'"
            aria-controls="qm-right-panel-questions"
            @click="rightTab = 'questions'"
          >题目</button>
        </div>
        <div
          v-if="rightTab === 'outline'"
          id="qm-right-panel-outline"
          class="qm-right-panel"
          role="tabpanel"
          aria-labelledby="qm-right-tab-outline"
        >
          <OutlinePanel
            :headings="currentDocument?.headings ?? []"
            :active-anchor="activeAnchor"
            @navigate="navigate"
          />
        </div>
        <div
          v-else
          id="qm-right-panel-questions"
          class="qm-right-panel"
          role="tabpanel"
          aria-labelledby="qm-right-tab-questions"
        >
          <QuestionPanel
            :document-id="currentDocument?.id ?? null"
            :document-title="currentDocument?.title ?? ''"
            :category-id="currentCategoryId"
            :active-anchor="activeAnchor ?? ''"
            :active-title="activeTitle"
            :refresh-token="questionToken"
            @preview-question="previewQuestionId = $event"
            @open-question="openBankTab"
            @create="openQuestionFromPanel"
          />
        </div>
      </aside>

      <!-- 拖拽遮罩只做视觉提示，不接收指针事件，避免抢走窗口级拖放。 -->
      <div v-if="dropActive" class="qm-drop-layer" aria-hidden="true">
        <div class="qm-drop-card">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 3v11" />
            <path d="m7.5 9.5 4.5 4.5 4.5-4.5" />
            <path d="M4 20h16" />
          </svg>
          <strong>松开以导入 Markdown</strong>
          <span>导入到「{{ listScope }}」，支持 .md 文件与文件夹</span>
        </div>
      </div>
    </div>

    <ContextMenu
      :open="menuState.open"
      :x="menuState.x"
      :y="menuState.y"
      :items="menuItems"
      @select="onMenuSelect"
      @close="closeMenu"
    />

    <DocumentDialog
      :document="docDialog"
      :categories="categories"
      :candidates="documents"
      :move-mode="moveMode"
      :saving="dialogSaving"
      :error="docDialogError"
      @submit="submitDocumentDialog"
      @move="submitMoveDialog"
      @delete="deleteDocumentFromDialog"
      @close="docDialog = null"
    />

    <ExportDialog
      :open="exportOpen"
      :filename="exportFileName"
      @confirm="exportDocument"
      @close="exportOpen = false"
    />

    <CategoryDialog
      :category="categoryDialog"
      :saving="dialogSaving"
      :error="categoryDialogError"
      @submit="submitCategoryDialog"
      @delete="deleteCategoryFromDialog"
      @close="categoryDialog = null"
    />

    <QuestionDialog
      v-if="questionDialogOpen"
      :preset="questionPreset"
      :categories="categories"
      :saving="questionSaving"
      :error="questionError"
      @submit="submitQuestion"
      @close="questionDialogOpen = false"
    />

    <QuestionPreviewDialog
      v-if="previewQuestionId !== null"
      :question-id="previewQuestionId"
      @close="previewQuestionId = null"
      @open-bank="openBankFromPreview"
    />
  </div>
</template>
