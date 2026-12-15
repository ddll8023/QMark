<!-- 关联位置选择器：桌面端三栏面板承载「知识库 → 文档 → 小节」，< 768px 降级为单栏三步切换（知识库 / 文档 / 小节）。
     弹窗内的三级下拉在知识库与文档都很多时，每级都要先缩小范围才能看到目标，路径太长；
     这里把三级并排，文档栏可搜索，点小节即完成添加。
     初始值来自阅读侧上下文（当前文档与当前小节），题库页新建时为空，从知识库开始浏览。 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { fetchDocument, fetchDocuments } from '../api/workspace'
import type { Category, DocumentSummary, Heading } from '../api/types'
import { messageOf } from '../api/client'
import QmButton from './QmButton.vue'

/** 回填给题目弹窗的一条关联。 */
export interface LinkPick {
  document_id: number
  document_title: string
  section_anchor: string
  section_title: string
}

const props = withDefaults(
  defineProps<{
    categories: Category[]
    initialCategoryId?: number | null
    initialDocumentId?: number | null
    initialAnchor?: string
  }>(),
  { initialCategoryId: null, initialDocumentId: null, initialAnchor: '' },
)

const emit = defineEmits<{ pick: [value: LinkPick]; close: [] }>()

interface TreeNode {
  anchor: string
  title: string
  level: number
  children: TreeNode[]
}

type MobileStep = 'category' | 'document' | 'section'

const categoryId = ref<number | null>(props.initialCategoryId ?? props.categories[0]?.id ?? null)
const documentId = ref<number | null>(props.initialDocumentId)
const step = ref<MobileStep>(props.initialDocumentId ? 'section' : props.initialCategoryId ? 'document' : 'category')
const documents = ref<DocumentSummary[]>([])
const headings = ref<Heading[]>([])
const expanded = ref<Set<string>>(new Set())
const query = ref('')
const loadingDocuments = ref(false)
const loadingHeadings = ref(false)
const error = ref<string | null>(null)

/** 知识库：直接来自 props，不需要额外请求。 */
const categoryList = computed(() => props.categories)

/** 文档：目录分组节点没有正文也没有小节，不参与选择。 */
const visibleDocuments = computed<DocumentSummary[]>(() => {
  const keyword = query.value.trim().toLowerCase()
  return documents.value
    .filter((item) => !item.is_group)
    .filter((item) => !keyword || item.title.toLowerCase().includes(keyword))
})

const currentDocument = computed<DocumentSummary | null>(() =>
  documents.value.find((item) => item.id === documentId.value) ?? null,
)

/** 扁平 headings → 树：按 level 弹栈归位，保持源文顺序。 */
const tree = computed<TreeNode[]>(() => {
  const roots: TreeNode[] = []
  const stack: TreeNode[] = []
  for (const heading of headings.value) {
    const node: TreeNode = { anchor: heading.anchor, title: heading.title, level: heading.level, children: [] }
    while (stack.length && stack[stack.length - 1].level >= node.level) stack.pop()
    if (stack.length) stack[stack.length - 1].children.push(node)
    else roots.push(node)
    stack.push(node)
  }
  return roots
})

/** 可见小节：折叠父节点时其子树不出现，depth 决定缩进。 */
const visibleRows = computed<{ anchor: string; title: string; depth: number; childCount: number; expanded: boolean }[]>(() => {
  const output: { anchor: string; title: string; depth: number; childCount: number; expanded: boolean }[] = []
  const walk = (nodes: TreeNode[], depth: number): void => {
    for (const node of nodes) {
      const isOpen = expanded.value.has(node.anchor)
      output.push({ anchor: node.anchor, title: node.title, depth, childCount: node.children.length, expanded: isOpen })
      if (node.children.length && isOpen) walk(node.children, depth + 1)
    }
  }
  walk(tree.value, 0)
  return output
})

function findPath(nodes: TreeNode[], anchor: string, trail: TreeNode[] = []): TreeNode[] {
  for (const node of nodes) {
    const next = [...trail, node]
    if (node.anchor === anchor) return next
    const hit = findPath(node.children, anchor, next)
    if (hit.length) return hit
  }
  return []
}

/** 展开策略：有初始小节时展开其祖先链，否则展开第一层。 */
function resetExpanded(): void {
  const next = new Set<string>()
  const initial = props.initialAnchor
  if (initial && documentId.value === props.initialDocumentId) {
    findPath(tree.value, initial).slice(0, -1).forEach((node) => next.add(node.anchor))
  } else {
    tree.value.forEach((node) => {
      if (node.children.length) next.add(node.anchor)
    })
  }
  expanded.value = next
}

async function loadDocuments(id: number | null): Promise<void> {
  documentId.value = null
  headings.value = []
  error.value = null
  if (id === null) {
    documents.value = []
    return
  }
  loadingDocuments.value = true
  try {
    documents.value = await fetchDocuments({ categoryId: id })
  } catch (cause) {
    error.value = messageOf(cause, '文档加载失败')
  } finally {
    loadingDocuments.value = false
  }
  // 阅读侧带入的文档若在当前知识库里，直接选中它；否则等用户点
  const target = props.initialDocumentId
  if (target && propCategoryMatches(id) && documents.value.some((item) => item.id === target)) {
    documentId.value = target
  }
}

/** 初始文档只在该知识库下匹配一次，用户随后换库不再回填。 */
function propCategoryMatches(id: number | null): boolean {
  return props.initialCategoryId !== null && props.initialCategoryId === id
}

async function loadHeadings(id: number | null): Promise<void> {
  query.value = ''
  if (id === null) {
    headings.value = []
    return
  }
  loadingHeadings.value = true
  error.value = null
  try {
    headings.value = (await fetchDocument(id)).headings
  } catch (cause) {
    error.value = messageOf(cause, '章节加载失败')
  } finally {
    loadingHeadings.value = false
  }
  resetExpanded()
}

function toggleNode(anchor: string): void {
  const next = new Set(expanded.value)
  if (next.has(anchor)) next.delete(anchor)
  else next.add(anchor)
  expanded.value = next
}

function pickCategory(id: number): void {
  categoryId.value = id
  step.value = 'document'
}

function pickDocument(id: number): void {
  documentId.value = id
  step.value = 'section'
}

function pickSection(anchor: string, title: string): void {
  const doc = currentDocument.value
  if (!doc) return
  emit('pick', {
    document_id: doc.id,
    document_title: doc.title,
    section_anchor: anchor,
    section_title: title,
  })
}

function pickWhole(): void {
  const doc = currentDocument.value
  if (!doc) return
  emit('pick', { document_id: doc.id, document_title: doc.title, section_anchor: '', section_title: '' })
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    event.stopPropagation()
    emit('close')
  }
}

onMounted(() => {
  // 文档加载完成后若带入了初始文档，内部的 documentId 赋值会触发小节加载
  void loadDocuments(categoryId.value)
  document.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => document.removeEventListener('keydown', onKeydown))

watch(categoryId, (id) => {
  query.value = ''
  void loadDocuments(id)
})

watch(documentId, (id) => {
  void loadHeadings(id)
})
</script>

<template>
  <div class="qm-scrim qm-rp-scrim" @pointerdown.self="emit('close')">
    <div class="qm-rp" role="dialog" aria-modal="true" aria-label="选择关联位置">
      <div class="qm-rp-head">
        <h3>选择关联位置</h3>
        <span class="qm-rp-sub">知识库 → 文档 → 小节</span>
        <QmButton icon-only aria-label="关闭" @click="emit('close')">
          <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M4 4l8 8M12 4l-8 8" />
          </svg>
        </QmButton>
      </div>

      <div class="qm-rp-steps" role="tablist" aria-label="选择步骤">
        <button
          type="button"
          role="tab"
          class="qm-rp-step"
          :class="{ active: step === 'category' }"
          :aria-selected="step === 'category'"
          @click="step = 'category'"
        >1. 知识库</button>
        <button
          type="button"
          role="tab"
          class="qm-rp-step"
          :class="{ active: step === 'document' }"
          :aria-selected="step === 'document'"
          @click="step = 'document'"
        >2. 文档</button>
        <button
          type="button"
          role="tab"
          class="qm-rp-step"
          :class="{ active: step === 'section' }"
          :aria-selected="step === 'section'"
          :disabled="documentId === null"
          @click="step = 'section'"
        >3. 小节</button>
      </div>

      <div class="qm-rp-cols" :data-step="step">
        <section class="qm-rp-col" :class="{ 'is-step-active': step === 'category' }">
          <p class="qm-rp-col-h">知识库 · {{ categoryList.length }}</p>
          <div class="qm-rp-list">
            <button
              v-for="item in categoryList"
              :key="item.id"
              type="button"
              class="qm-rp-row"
              :class="{ on: item.id === categoryId }"
              @click="pickCategory(item.id)"
            >
              <span class="qm-rp-t">{{ item.name }}</span>
              <span class="qm-rp-n">{{ item.doc_count }}</span>
            </button>
          </div>
        </section>

        <section class="qm-rp-col" :class="{ 'is-step-active': step === 'document' }">
          <p class="qm-rp-col-h">文档 · {{ visibleDocuments.length }}</p>
          <input v-model="query" class="qm-input qm-rp-search" type="text" spellcheck="false" placeholder="搜索文档标题" aria-label="搜索文档标题" />
          <div class="qm-rp-list">
            <button
              v-for="item in visibleDocuments"
              :key="item.id"
              type="button"
              class="qm-rp-row"
              :class="{ on: item.id === documentId }"
              @click="pickDocument(item.id)"
            >
              <span class="qm-rp-t">{{ item.title }}</span>
              <span class="qm-rp-n">{{ item.section_count }}</span>
            </button>
            <p v-if="!visibleDocuments.length" class="qm-rp-empty">{{ loadingDocuments ? '加载中…' : '没有匹配的文档' }}</p>
          </div>
        </section>

        <section class="qm-rp-col qm-rp-col-tree" :class="{ 'is-step-active': step === 'section' }">
          <p class="qm-rp-col-h">{{ currentDocument ? `${currentDocument.title} · ${headings.length} 节` : '小节' }}</p>
          <div class="qm-rp-list">
            <template v-if="documentId !== null">
              <button type="button" class="qm-rp-row qm-rp-whole" @click="pickWhole">
                <span class="qm-rp-t">整篇文档</span>
              </button>
              <div
                v-for="row in visibleRows"
                :key="row.anchor"
                class="qm-rp-node"
                :style="{ paddingLeft: `${row.depth * 16}px` }"
              >
                <button
                  v-if="row.childCount"
                  type="button"
                  class="qm-rp-tri"
                  :aria-expanded="row.expanded"
                  :aria-label="`${row.expanded ? '折叠' : '展开'} ${row.title}`"
                  @click="toggleNode(row.anchor)"
                >
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 5 7 7-7 7" /></svg>
                </button>
                <span v-else class="qm-rp-tri-sp" aria-hidden="true"></span>
                <button type="button" class="qm-rp-node-t" @click="pickSection(row.anchor, row.title)">{{ row.title }}</button>
              </div>
              <p v-if="!visibleRows.length" class="qm-rp-empty">{{ loadingHeadings ? '加载中…' : '这篇文档没有小节' }}</p>
            </template>
            <p v-else class="qm-rp-empty">先在左侧选一篇文档</p>
          </div>
        </section>
      </div>

      <p v-if="error" class="qm-rp-error" role="alert">{{ error }}</p>
      <div class="qm-rp-foot">点小节即添加；选「整篇文档」只关联文档本身。</div>
    </div>
  </div>
</template>
