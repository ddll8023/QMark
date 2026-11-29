<!-- 管理视图：分类列 + 文档表格，承载筛选、排序、批量移动与回收站恢复。 -->
<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import ActionMenu from '../components/ActionMenu.vue'
import CategoryPanel from '../components/CategoryPanel.vue'
import { requestConfirm } from '../composables/useConfirm.js'
import { useActionMenu } from '../composables/useActionMenu.js'
import { useAdmin } from '../composables/useAdmin.js'

const emit = defineEmits(['open-document'])

const admin = useAdmin()
const {
  categories,
  view,
  categoryScope,
  keyword,
  sort,
  selected,
  status,
  error,
  busy,
  rows,
  counts,
  allSelected,
} = admin

const rowMenu = useActionMenu()
const rowMenuOpen = rowMenu.open
const rowMenuAnchor = rowMenu.anchor
const rowMenuItems = rowMenu.items

const moveMenu = useActionMenu()
const moveMenuOpen = moveMenu.open
const moveMenuAnchor = moveMenu.anchor
const moveMenuItems = moveMenu.items

const editingDocId = ref(null)
const editingTitle = ref('')
const titleInput = ref(null)

function setTitleInput(element) {
  if (element) titleInput.value = element
}

const COLUMNS = [
  { key: 'title', label: '标题' },
  { key: 'category', label: '分类' },
  { key: 'headings', label: '章节', numeric: true },
  { key: 'question_count', label: '关联题', numeric: true },
  { key: 'updated_at', label: '更新时间' },
]

// 回收站视图下同一列承载删除时间，表头随视图切换。
const columns = computed(() =>
  COLUMNS.map((column) =>
    column.key === 'updated_at' && view.value === 'trash'
      ? { ...column, label: '删除时间' }
      : column,
  ),
)

const categoryOptions = computed(() => [
  ...categories.value.map((category) => ({ key: `move:${category.id}`, label: category.name })),
  { key: 'sep', separator: true },
  { key: 'move:null', label: '未分类' },
])

function categoryName(doc) {
  if (!doc.category_id) return '未分类'
  return categories.value.find((item) => item.id === doc.category_id)?.name || '未知分类'
}

/** 后端时间为无时区 UTC，补 Z 后按本地时区显示，避免整体偏移 8 小时。 */
function formatTime(value) {
  if (!value) return '—'
  const normalized = /[zZ]|[+-]\d{2}:\d{2}$/.test(value) ? value : `${value}Z`
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return '—'
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function toggleSort(key) {
  if (sort.by === key) sort.dir = sort.dir === 'asc' ? 'desc' : 'asc'
  else {
    sort.by = key
    sort.dir = key === 'title' ? 'asc' : 'desc'
  }
}

function sortMark(key) {
  if (sort.by !== key) return ''
  return sort.dir === 'asc' ? '↑' : '↓'
}

/* 分类 */
function onSelectCategory(scope) {
  categoryScope.value = scope
  admin.clearSelection()
}

async function onRemoveCategory(category) {
  const affected = counts.value.byCategory?.[category.id] || 0
  const ok = await requestConfirm({
    title: `删除分类「${category.name}」？`,
    description: affected
      ? `该分类下的 ${affected} 篇文档将转为未分类，文档正文与题目关联不受影响。`
      : '该分类下没有文档。',
    confirmLabel: '删除分类',
    danger: true,
  })
  if (ok) await admin.deleteCategory(category)
}

/* 行菜单 */
function openRowMenu(event, doc) {
  const items = view.value === 'trash'
    ? [
        { key: 'restore', label: '恢复' },
        { key: 'sep', separator: true },
        { key: 'purge', label: '彻底删除', danger: true },
      ]
    : [
        { key: 'open', label: '打开阅读' },
        { key: 'rename', label: '重命名' },
        { key: 'move', label: '移动到分类' },
        { key: 'sep', separator: true },
        { key: 'trash', label: '移入回收站', danger: true },
      ]
  rowMenu.toggle(event, items, doc)
}

async function onRowMenuSelect(key) {
  const doc = rowMenu.context.value
  rowMenu.close()
  if (!doc) return

  if (key === 'open') emit('open-document', doc.id)
  if (key === 'trash') await admin.trashOne(doc)
  if (key === 'restore') await admin.restoreOne(doc)
  if (key === 'rename') startRename(doc)
  if (key === 'move') openMoveMenu(rowMenuAnchor.value, doc)
  if (key === 'purge') {
    const ok = await requestConfirm({
      title: '彻底删除这篇文档？',
      description: '正文与锚点标记将永久删除，已关联的题目会保留在题库中但失去原文入口。此操作无法撤销。',
      detail: doc.title,
      confirmLabel: '彻底删除',
      danger: true,
    })
    if (ok) await admin.purgeOne(doc)
  }
}

/* 移动 */
function openMoveMenu(anchor, doc) {
  moveMenu.toggle(
    { currentTarget: anchor },
    categoryOptions.value,
    doc,
  )
}

async function onMoveSelect(key) {
  const doc = moveMenu.context.value
  moveMenu.close()
  if (!key.startsWith('move:')) return
  const raw = key.slice(5)
  const categoryId = raw === 'null' ? null : Number(raw)

  if (doc) {
    await admin.updateDoc(doc.id, { category_id: categoryId })
    return
  }
  await admin.moveSelected(categoryId)
}

function openBulkMove(event) {
  moveMenu.toggle(event, categoryOptions.value, null)
}

/* 行内重命名 */
async function startRename(doc) {
  editingDocId.value = doc.id
  editingTitle.value = doc.title
  await nextTick()
  titleInput.value?.focus()
  titleInput.value?.select()
}

async function commitRename() {
  if (editingDocId.value === null) return
  const id = editingDocId.value
  const title = editingTitle.value.trim()
  editingDocId.value = null
  if (title) await admin.updateDoc(id, { title })
}

/* 新建 */
async function createDocument() {
  const categoryId = typeof categoryScope.value === 'number' ? categoryScope.value : null
  const created = await admin.createDoc(categoryId)
  if (created) emit('open-document', created.id)
}

function clearFilters() {
  keyword.value = ''
  categoryScope.value = 'all'
}

const emptyState = computed(() => {
  if (view.value === 'trash') {
    return { title: '回收站是空的', description: '删除的文档会先放在这里，恢复后回到原分类。' }
  }
  if (keyword.value.trim() || categoryScope.value !== 'all') {
    return { title: '没有匹配的文档', description: '当前筛选条件下没有结果。' }
  }
  return { title: '还没有文档', description: '新建一篇 Markdown 文档，或从本地导入已有的 .md 文件。' }
})

onMounted(async () => {
  await admin.load()
  // 首次进入若已无文档，分类列仍需要真实计数，load 已覆盖两份列表。
})
</script>

<template>
  <div class="qm-admin">
    <header class="qm-admin-head">
      <div>
        <h1>知识点管理</h1>
        <p class="qm-admin-stats">
          <span><b>{{ counts.total }}</b> 篇文档</span>
          <span><b>{{ categories.length }}</b> 个分类</span>
          <span><b>{{ counts.uncategorized }}</b> 篇未分类</span>
          <span v-if="counts.trash"><b>{{ counts.trash }}</b> 篇在回收站</span>
        </p>
      </div>
      <span class="qm-spacer"></span>
      <button type="button" class="qm-btn primary" :disabled="busy" @click="createDocument">新建文档</button>
    </header>

    <div class="qm-admin-body">
      <CategoryPanel
        :categories="categories"
        :counts="counts"
        :scope="categoryScope"
        @select="onSelectCategory"
        @create="admin.createCategory"
        @rename="({ id, name }) => admin.renameCategory(id, name)"
        @remove="onRemoveCategory"
        @move="({ id, direction }) => admin.moveCategory(id, direction)"
      />

      <section class="qm-admin-main">
        <div class="qm-admin-toolbar">
          <label class="qm-search">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
            <input v-model="keyword" type="search" placeholder="筛选标题" aria-label="按标题筛选" />
          </label>

          <div class="qm-viewtabs" role="tablist" aria-label="文档与回收站">
            <button
              type="button"
              role="tab"
              class="qm-viewtab"
              :class="{ active: view === 'documents' }"
              :aria-selected="view === 'documents'"
              @click="view = 'documents'; admin.clearSelection()"
            >文档</button>
            <button
              type="button"
              role="tab"
              class="qm-viewtab"
              :class="{ active: view === 'trash' }"
              :aria-selected="view === 'trash'"
              @click="view = 'trash'; admin.clearSelection()"
            >回收站<span v-if="counts.trash" class="qm-viewtab-count">{{ counts.trash }}</span></button>
          </div>

          <span class="qm-spacer"></span>
          <span class="qm-admin-count">共 {{ rows.length }} 项</span>
        </div>

        <div v-if="view === 'documents' && selected.size" class="qm-bulkbar">
          <strong>已选 {{ selected.size }} 项</strong>
          <button type="button" class="qm-btn" :disabled="busy" @click="openBulkMove">移动到分类</button>
          <button type="button" class="qm-btn danger" :disabled="busy" @click="admin.trashSelected">移入回收站</button>
          <button type="button" class="qm-bulk-clear" @click="admin.clearSelection">取消选择</button>
        </div>

        <p v-if="error" class="qm-error" role="alert">{{ error }}</p>

        <div class="qm-table-wrap">
          <table class="qm-table">
            <thead>
              <tr>
                <th v-if="view === 'documents'" class="qm-col-check">
                  <input
                    type="checkbox"
                    class="qm-checkbox"
                    :checked="allSelected"
                    aria-label="全选当前列表"
                    @change="admin.toggleAll($event.target.checked)"
                  />
                </th>
                <th
                  v-for="column in columns"
                  :key="column.key"
                  :class="[`qm-col-${column.key}`, { numeric: column.numeric }]"
                >
                  <button type="button" class="qm-th-sort" @click="toggleSort(column.key)">
                    {{ column.label }}<span v-if="sortMark(column.key)" class="qm-sort-mark">{{ sortMark(column.key) }}</span>
                  </button>
                </th>
                <th class="qm-col-actions"></th>
              </tr>
            </thead>

            <tbody v-if="rows.length">
              <tr
                v-for="doc in rows"
                :key="doc.id"
                :class="{ 'is-selected': selected.has(doc.id) }"
              >
                <td v-if="view === 'documents'" class="qm-col-check">
                  <input
                    type="checkbox"
                    class="qm-checkbox"
                    :checked="selected.has(doc.id)"
                    :aria-label="`选择 ${doc.title}`"
                    @change="admin.toggle(doc.id)"
                  />
                </td>
                <td class="qm-col-title">
                  <input
                    v-if="editingDocId === doc.id"
                    :ref="setTitleInput"
                    v-model="editingTitle"
                    class="qm-inline-input"
                    aria-label="文档标题"
                    @keydown.enter.prevent="commitRename"
                    @keydown.esc.prevent="editingDocId = null"
                    @blur="commitRename"
                  />
                  <button v-else type="button" class="qm-doc-title" @click="startRename(doc)">{{ doc.title }}</button>
                </td>
                <td class="qm-col-category">
                  <span class="qm-badge" :class="{ muted: !doc.category_id }">{{ categoryName(doc) }}</span>
                </td>
                <td class="qm-col-headings numeric">{{ doc.headings?.length || 0 }}</td>
                <td class="qm-col-question_count numeric">{{ doc.question_count || 0 }}</td>
                <td class="qm-col-updated_at muted">
                  {{ view === 'trash' ? formatTime(doc.deleted_at) : formatTime(doc.updated_at) }}
                </td>
                <td class="qm-col-actions">
                  <button
                    type="button"
                    class="qm-row-more"
                    aria-label="文档操作"
                    aria-haspopup="menu"
                    @click="openRowMenu($event, doc)"
                  >⋯</button>
                </td>
              </tr>
            </tbody>
          </table>

          <div v-if="!rows.length && status !== 'loading'" class="qm-admin-empty">
            <p class="qm-empty-title">{{ emptyState.title }}</p>
            <p class="qm-empty-desc">{{ emptyState.description }}</p>
            <button
              v-if="view === 'documents' && (keyword.trim() || categoryScope !== 'all')"
              type="button"
              class="qm-btn"
              @click="clearFilters"
            >清空筛选</button>
            <button v-else-if="view === 'documents'" type="button" class="qm-btn primary" @click="createDocument">新建文档</button>
          </div>

          <p v-if="status === 'loading'" class="qm-admin-loading">加载中…</p>
        </div>
      </section>
    </div>

    <ActionMenu
      :open="rowMenuOpen"
      :anchor="rowMenuAnchor"
      :items="rowMenuItems"
      @select="onRowMenuSelect"
      @close="rowMenu.close"
    />
    <ActionMenu
      :open="moveMenuOpen"
      :anchor="moveMenuAnchor"
      :items="moveMenuItems"
      @select="onMoveSelect"
      @close="moveMenu.close"
    />
  </div>
</template>
