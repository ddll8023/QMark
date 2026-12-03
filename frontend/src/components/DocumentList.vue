<!-- 目录栏：当前知识库的目录树，分组与文档同层渲染；支持折叠、子节点、层级操作与拖拽排序（同级插入线 / 成为子项描边），表头「＋」展开新建与导入入口。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { formatWords } from '../utils/format'
import type { DocumentSummary } from '../api/types'
import type { TreeNode } from '../composables/useLibrary'
import QmButton from './QmButton.vue'
import QmTooltip from './QmTooltip.vue'

const props = withDefaults(
  defineProps<{
    tree?: TreeNode[]
    currentDocumentId?: number | null
    categoryName?: string
    busy?: boolean
    /** 显示返回知识库列表的入口；列表页形态下由工作台开启。 */
    backable?: boolean
    /** 空态文案：范围不同，措辞由调用方给出。 */
    emptyHint?: string
  }>(),
  {
    tree: () => [],
    currentDocumentId: null,
    categoryName: '全部文档',
    busy: false,
    backable: false,
    emptyHint: '该分类下暂无文档，可将 .md 文件拖入导入',
  },
)

const emit = defineEmits<{
  'select-document': [id: number]
  'create-menu': [event: MouseEvent]
  'context-menu': [payload: { event: MouseEvent; doc: DocumentSummary }]
  reorder: [payload: { id: number; parentId: number | null; orderedIds: number[] }]
  back: []
}>()

/** 折叠状态按文档标识持久化，标题改字不影响。 */
const STORAGE_KEY = 'qmark.tree.collapsed'
const collapsed = ref<Set<number>>(loadCollapsed())

function loadCollapsed(): Set<number> {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    const parsed: unknown = raw ? JSON.parse(raw) : []
    if (!Array.isArray(parsed)) return new Set()
    return new Set(parsed.filter((item): item is number => typeof item === 'number'))
  } catch {
    return new Set()
  }
}

watch(collapsed, (value) => {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify([...value]))
  } catch {
    // 存储不可用时只保留本次会话状态
  }
})

function toggle(id: number): void {
  const next = new Set(collapsed.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  collapsed.value = next
}

/** 扁平化可见节点：折叠节点的子树不产出，渲染层无需递归组件。 */
interface VisibleNode {
  doc: DocumentSummary
  depth: number
  hasChildren: boolean
  open: boolean
}

const visibleNodes = computed<VisibleNode[]>(() => {
  const out: VisibleNode[] = []
  const walk = (nodes: TreeNode[]): void => {
    for (const node of nodes) {
      const open = !collapsed.value.has(node.doc.id)
      out.push({ doc: node.doc, depth: node.depth, hasChildren: node.children.length > 0, open })
      if (open && node.children.length) walk(node.children)
    }
  }
  walk(props.tree)
  return out
})

/** 当前文档若有折叠祖先则逐层展开，保证选中项可见。 */
watch(
  () => props.currentDocumentId,
  (id) => {
    if (id === null) return
    const hit = visibleNodes.value.find((node) => node.doc.id === id)
    if (hit) return
    const ancestors: number[] = []
    const walk = (nodes: TreeNode[]): boolean => {
      for (const node of nodes) {
        if (node.doc.id === id) return true
        if (walk(node.children)) {
          ancestors.push(node.doc.id)
          return true
        }
      }
      return false
    }
    if (!walk(props.tree) || !ancestors.length) return
    const next = new Set(collapsed.value)
    for (const ancestor of ancestors) next.delete(ancestor)
    collapsed.value = next
  },
  { immediate: true },
)

/** 分组是容器不是内容：点击只切换展开，不改变右侧正文。 */
function pick(node: VisibleNode): void {
  if (node.doc.is_group) {
    if (node.hasChildren) toggle(node.doc.id)
    return
  }
  emit('select-document', node.doc.id)
}

/* ---------- 拖拽排序 ---------- */
type DropPosition = 'before' | 'after' | 'inside'

const draggingId = ref<number | null>(null)
const dropHint = ref<{ id: number; position: DropPosition } | null>(null)

function findTreeNode(nodes: TreeNode[], id: number): TreeNode | null {
  for (const node of nodes) {
    if (node.doc.id === id) return node
    const hit = findTreeNode(node.children, id)
    if (hit) return hit
  }
  return null
}

/** 目标父级的同级顺序；树节点已按 sort_order 排好，直接取即可。 */
function siblingsOf(parentId: number | null): DocumentSummary[] {
  if (parentId === null) return props.tree.map((node) => node.doc)
  return findTreeNode(props.tree, parentId)?.children.map((node) => node.doc) ?? []
}

/** targetId 是否在 ancestorId 的子树内，用于拦截「拖进自己的后代」。 */
function isDescendant(ancestorId: number, targetId: number): boolean {
  const children = findTreeNode(props.tree, ancestorId)?.children ?? []
  return children.some((node) => node.doc.id === targetId || isDescendant(node.doc.id, targetId))
}

function onDragStart(event: DragEvent, doc: DocumentSummary): void {
  draggingId.value = doc.id
  dropHint.value = null
  if (!event.dataTransfer) return
  event.dataTransfer.effectAllowed = 'move'
  // 部分浏览器要求写入数据才启动拖拽，取值本身不用。
  event.dataTransfer.setData('text/plain', String(doc.id))
}

function onDragOver(event: DragEvent, doc: DocumentSummary): void {
  const id = draggingId.value
  if (id === null || id === doc.id || isDescendant(id, doc.id)) {
    dropHint.value = null
    return
  }
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const ratio = (event.clientY - rect.top) / rect.height
  // 分组行的中段表示「成为子项」，上下窄带仍是同级插入；文档行只有上下半区。
  const position: DropPosition = doc.is_group
    ? ratio < 0.3
      ? 'before'
      : ratio > 0.7
        ? 'after'
        : 'inside'
    : ratio < 0.5
      ? 'before'
      : 'after'
  dropHint.value = { id: doc.id, position }
}

function onDragLeave(doc: DocumentSummary): void {
  if (dropHint.value?.id === doc.id) dropHint.value = null
}

function onDragEnd(): void {
  draggingId.value = null
  dropHint.value = null
}

function onDrop(event: DragEvent, doc: DocumentSummary): void {
  const id = draggingId.value
  const hint = dropHint.value
  draggingId.value = null
  dropHint.value = null
  if (id === null || !hint || hint.id !== doc.id) return
  event.preventDefault()
  const moved = computeReorder(id, doc, hint.position)
  if (moved) emit('reorder', moved)
}

/** 按落点算出目标父级与完整同级顺序；成为子项时先展开目标分组，便于立刻看到结果。 */
function computeReorder(
  id: number,
  target: DocumentSummary,
  position: DropPosition,
): { id: number; parentId: number | null; orderedIds: number[] } | null {
  const parentId = position === 'inside' ? target.id : target.parent_id
  const ordered = siblingsOf(parentId)
    .map((item) => item.id)
    .filter((item) => item !== id)
  if (position === 'inside') {
    ordered.push(id)
    const next = new Set(collapsed.value)
    next.delete(target.id)
    collapsed.value = next
    return { id, parentId, orderedIds: ordered }
  }
  const index = ordered.indexOf(target.id)
  if (index < 0) return null
  ordered.splice(position === 'before' ? index : index + 1, 0, id)
  return { id, parentId, orderedIds: ordered }
}
</script>

<template>
  <aside class="qm-list-col" aria-label="知识库目录">
    <div class="qm-panel-head">
      <QmTooltip v-if="props.backable" text="返回知识库列表">
        <QmButton icon-only aria-label="返回知识库列表" @click="emit('back')">
          <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M9.8 3.6 5.4 8l4.4 4.4" />
          </svg>
        </QmButton>
      </QmTooltip>
      <QmTooltip class="qm-list-scope-wrap" :text="props.categoryName">
        <span class="qm-list-scope">{{ props.categoryName }}</span>
      </QmTooltip>
      <span class="qm-list-actions">
        <QmTooltip text="新建或导入">
          <QmButton
            icon-only
            :disabled="props.busy"
            aria-haspopup="menu"
            aria-label="新建或导入"
            @click="emit('create-menu', $event)"
          >
            <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
              <path d="M8 3.5v9M3.5 8h9" />
            </svg>
          </QmButton>
        </QmTooltip>
      </span>
    </div>

    <div class="qm-docs" role="tree" aria-label="知识库目录">
      <div
        v-for="node in visibleNodes"
        :key="node.doc.id"
        class="qm-doc-row"
        :class="{ 'is-group': node.doc.is_group, 'is-dragging': draggingId === node.doc.id }"
        role="treeitem"
        :aria-level="node.depth + 1"
        :aria-expanded="node.hasChildren ? node.open : undefined"
        :aria-selected="props.currentDocumentId === node.doc.id"
        :style="{ '--indent': node.depth * 12 + 'px' }"
        :draggable="!props.busy"
        :data-drop="dropHint?.id === node.doc.id ? dropHint.position : undefined"
        @dragstart="onDragStart($event, node.doc)"
        @dragover="onDragOver($event, node.doc)"
        @dragleave="onDragLeave(node.doc)"
        @drop="onDrop($event, node.doc)"
        @dragend="onDragEnd"
        @contextmenu.prevent="emit('context-menu', { event: $event, doc: node.doc })"
      >
        <button
          v-if="node.hasChildren"
          type="button"
          class="qm-tree-tri"
          :aria-expanded="node.open"
          :aria-label="node.open ? '折叠子节点' : '展开子节点'"
          @click="toggle(node.doc.id)"
        >▶</button>
        <span v-else class="qm-tree-tri spacer" aria-hidden="true"></span>
        <button
          type="button"
          class="qm-doc"
          :class="{ active: props.currentDocumentId === node.doc.id, 'is-group': node.doc.is_group }"
          @click="pick(node)"
        >
          <span class="qm-doc-title">
            <span class="qm-doc-kind" aria-hidden="true">
              <svg v-if="node.doc.is_group" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
                <path d="M2.4 4.4h3.9l1.2 1.5h5.1a.9.9 0 0 1 .9.9v5.3a.9.9 0 0 1-.9.9H3.3a.9.9 0 0 1-.9-.9V5.3a.9.9 0 0 1 .9-.9Z" />
              </svg>
              <svg v-else viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
                <path d="M4 2.4h4.9L12 5.5v8.1a.8.8 0 0 1-.8.8H4.8a.8.8 0 0 1-.8-.8V3.2a.8.8 0 0 1 .8-.8Z" />
                <path d="M8.7 2.6v3.1h3.1" />
              </svg>
            </span>{{ node.doc.title }}
          </span>
          <span class="qm-doc-tail">
            {{ node.doc.is_group ? node.doc.child_count : formatWords(node.doc.word_count) }}
          </span>
        </button>
        <button
          type="button"
          class="qm-doc-more"
          :aria-label="`更多操作 ${node.doc.title}`"
          @click="emit('context-menu', { event: $event, doc: node.doc })"
        >⋯</button>
      </div>
      <p v-if="!props.tree.length" class="qm-empty">{{ props.emptyHint }}</p>
    </div>
  </aside>
</template>
