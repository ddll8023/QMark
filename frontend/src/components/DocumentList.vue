<!-- 目录树栏：当前范围下的文档目录树，支持折叠、子文档与层级操作；表头「＋」展开新建与导入入口。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { formatWords, relativeTime } from '../utils/format'
import type { DocumentSummary } from '../api/types'
import type { TreeNode } from '../composables/useLibrary'

const props = withDefaults(
  defineProps<{
    tree?: TreeNode[]
    currentDocumentId?: number | null
    categoryName?: string
    busy?: boolean
    /** 空态文案：范围（全部 / 暂存箱 / 某分类）不同，措辞由调用方给出。 */
    emptyHint?: string
  }>(),
  { tree: () => [], currentDocumentId: null, categoryName: '全部文档', busy: false, emptyHint: '该分类下暂无文档，可将 .md 文件拖入导入' },
)

const emit = defineEmits<{
  'select-document': [id: number]
  'create-menu': [event: MouseEvent]
  'context-menu': [payload: { event: MouseEvent; doc: DocumentSummary }]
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

const total = computed(() => visibleNodes.value.length)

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
</script>

<template>
  <aside class="qm-list-col" aria-label="文档目录">
    <div class="qm-panel-head">
      <span class="qm-list-scope" :title="props.categoryName">{{ props.categoryName }}</span>
      <span class="qm-list-actions">
        <span class="qm-list-count">{{ total }}</span>
        <button type="button" :disabled="props.busy" aria-haspopup="menu" aria-label="新建或导入" title="新建或导入" @click="emit('create-menu', $event)">＋</button>
      </span>
    </div>

    <div class="qm-docs" role="tree" aria-label="文档目录">
      <div
        v-for="node in visibleNodes"
        :key="node.doc.id"
        class="qm-doc-row"
        role="treeitem"
        :aria-level="node.depth + 1"
        :aria-expanded="node.hasChildren ? node.open : undefined"
        :aria-selected="props.currentDocumentId === node.doc.id"
        :style="{ '--indent': node.depth * 16 + 'px' }"
        @contextmenu.prevent="emit('context-menu', { event: $event, doc: node.doc })"
      >
        <button
          v-if="node.hasChildren"
          type="button"
          class="qm-tree-tri"
          :aria-expanded="node.open"
          :aria-label="node.open ? '折叠子文档' : '展开子文档'"
          @click="toggle(node.doc.id)"
        >▶</button>
        <span v-else class="qm-tree-tri spacer" aria-hidden="true"></span>
        <button
          type="button"
          class="qm-doc"
          :class="{ active: props.currentDocumentId === node.doc.id }"
          @click="emit('select-document', node.doc.id)"
        >
          <span class="qm-doc-title">{{ node.doc.title }}</span>
          <span v-if="node.doc.excerpt" class="qm-doc-excerpt">{{ node.doc.excerpt }}</span>
          <span class="qm-doc-meta">
            <span>{{ relativeTime(node.doc.updated_at) }}</span>
            <span class="sep" aria-hidden="true">·</span>
            <span>{{ formatWords(node.doc.word_count) }}</span>
            <template v-if="node.doc.section_count">
              <span class="sep" aria-hidden="true">·</span>
              <span>{{ node.doc.section_count }} 节</span>
            </template>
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
