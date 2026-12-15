<!-- 小标题选择器：层级数据量大（三级以上、二十节以上）且需要检索，因此用居中面板承载，
     而不是锚定在 185px 触发器下方的 Popover——后者受列宽与 232px 高度上限双重挤压，一屏放不下层级。
     这是对 form/tree-select.md「浮层选型为 Popover」的例外，已获用户同意。
     锚点可指向任意层级，所以非叶子节点本身也可选；点箭头只展折、点行文本才选中。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import type { Heading } from '../api/types'
import { occupyLayer } from '../composables/useAnchoredLayer'
import QmButton from './QmButton.vue'

/** 树节点：由后端扁平的 headings（anchor + level + title）按 level 归位得到。 */
interface TreeNode {
  anchor: string
  title: string
  level: number
  children: TreeNode[]
}

/** 可见行；whole 为「整篇文档」特例行，parent 指向父行下标（根为 -1）。 */
interface Row {
  anchor: string
  title: string
  depth: number
  childCount: number
  expanded: boolean
  whole: boolean
  parent: number
}

const props = withDefaults(
  defineProps<{
    /** 选中的小标题锚点；null 表示尚未选择，空串表示整篇文档。 */
    modelValue: string | null
    headings: Heading[]
    /** 面板头部说明：当前文档标题，让用户确认正在给哪一篇选节。 */
    sourceLabel?: string
    /** 整篇文档选项的文案，题库筛选用「全部小标题」。 */
    wholeLabel?: string
    placeholder?: string
    disabled?: boolean
    ariaLabel?: string
  }>(),
  { sourceLabel: '', wholeLabel: '整篇文档', placeholder: '选择小标题', disabled: false, ariaLabel: '' },
)

const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

/** 遮罩高于题目弹窗（100），低于确认框（110）。 */
const PICKER_Z = 108
/** 每级缩进：面板空间充足，比下拉的 15px 略宽，长标题的层级更易分辨。 */
const INDENT = 18

const open = ref(false)
const activeIndex = ref(0)
/** 行 id 基名：配合 aria-activedescendant，容器聚焦时读屏能播报当前活动行。 */
const baseId = useId()
function rowDomId(index: number): string {
  return `${baseId}-row-${index}`
}
const query = ref('')
const expanded = ref<Set<string>>(new Set())
const triggerRef = ref<HTMLButtonElement | null>(null)
const searchRef = ref<HTMLInputElement | null>(null)
const listRef = ref<HTMLDivElement | null>(null)
/** 浮层栈占位：面板打开时持有，关闭或卸载时释放。 */
let releaseLayer: (() => void) | null = null

/** 扁平 headings → 树：按 level 弹栈归位，保持源文顺序。 */
const tree = computed<TreeNode[]>(() => {
  const roots: TreeNode[] = []
  const stack: TreeNode[] = []
  for (const heading of props.headings) {
    const node: TreeNode = { anchor: heading.anchor, title: heading.title, level: heading.level, children: [] }
    while (stack.length && stack[stack.length - 1].level >= node.level) stack.pop()
    if (stack.length) stack[stack.length - 1].children.push(node)
    else roots.push(node)
    stack.push(node)
  }
  return roots
})

/** 从根到目标锚点的路径；锚点不在当前大纲中时返回空数组。 */
function findPath(nodes: TreeNode[], anchor: string, trail: TreeNode[] = []): TreeNode[] {
  for (const node of nodes) {
    const next = [...trail, node]
    if (node.anchor === anchor) return next
    const hit = findPath(node.children, anchor, next)
    if (hit.length) return hit
  }
  return []
}

/** 触发器按路径分段：祖先付次级色、末段主色；超宽时从头部裁切保住末段。 */
const selectedPath = computed<{ ancestors: string[]; leaf: string }>(() => {
  if (props.modelValue === null) return { ancestors: [], leaf: props.placeholder }
  if (props.modelValue === '') return { ancestors: [], leaf: props.wholeLabel }
  const path = findPath(tree.value, props.modelValue)
  if (!path.length) return { ancestors: [], leaf: props.placeholder }
  const titles = path.map((node) => node.title)
  return { ancestors: titles.slice(0, -1), leaf: titles[titles.length - 1] }
})

/** 面板底栏：完整路径，确认选中的是整支而不只是末级。 */
const selectedPathText = computed<string>(() => {
  if (props.modelValue === null) return '尚未选择'
  if (props.modelValue === '') return props.wholeLabel
  const path = findPath(tree.value, props.modelValue)
  return path.length ? path.map((node) => node.title).join(' › ') : '尚未选择'
})

/** 默认展开：有选中项时展开其祖先链，否则展开第一层。 */
function resetExpanded(): void {
  const next = new Set<string>()
  if (props.modelValue) {
    findPath(tree.value, props.modelValue).slice(0, -1).forEach((node) => next.add(node.anchor))
  } else {
    tree.value.forEach((node) => {
      if (node.children.length) next.add(node.anchor)
    })
  }
  expanded.value = next
}

function matches(node: TreeNode, keyword: string): boolean {
  if (!keyword) return true
  if (node.title.toLowerCase().includes(keyword)) return true
  return node.children.some((child) => matches(child, keyword))
}

/** 可见行：搜索态一律展开命中分支，忽略手动折叠状态。 */
const rows = computed<Row[]>(() => {
  const output: Row[] = [
    { anchor: '', title: props.wholeLabel, depth: 0, childCount: 0, expanded: false, whole: true, parent: -1 },
  ]
  const keyword = query.value.trim().toLowerCase()
  const walk = (nodes: TreeNode[], depth: number, parent: number): void => {
    for (const node of nodes) {
      if (keyword && !matches(node, keyword)) continue
      const index = output.length
      const isOpen = keyword ? true : expanded.value.has(node.anchor)
      output.push({
        anchor: node.anchor,
        title: node.title,
        depth,
        childCount: node.children.length,
        expanded: isOpen,
        whole: false,
        parent,
      })
      if (node.children.length && isOpen) walk(node.children, depth + 1, index)
    }
  }
  walk(tree.value, 0, 0)
  return output
})

const matchedCount = computed<number>(() => rows.value.length - 1)

const selectedRowIndex = computed<number>(() => {
  const index = rows.value.findIndex((row) => (row.whole ? props.modelValue === '' : row.anchor === props.modelValue))
  return index >= 0 ? index : 0
})

function openPanel(): void {
  if (props.disabled) return
  query.value = ''
  resetExpanded()
  open.value = true
  // 登记到浮层栈：面板打开期间，外层浮层（如筛选 Popover）不响应 Esc
  releaseLayer = occupyLayer()
  activeIndex.value = selectedRowIndex.value
  void nextTick(() => searchRef.value?.focus())
}

function closePanel(restoreFocus: boolean): void {
  if (!open.value) return
  open.value = false
  releaseLayer?.()
  releaseLayer = null
  if (restoreFocus) triggerRef.value?.focus()
}

function pick(anchor: string): void {
  emit('update:modelValue', anchor)
  closePanel(true)
}

function toggleNode(anchor: string): void {
  const next = new Set(expanded.value)
  if (next.has(anchor)) next.delete(anchor)
  else next.add(anchor)
  expanded.value = next
}

function moveActive(step: number): void {
  const last = rows.value.length - 1
  activeIndex.value = Math.min(Math.max(0, activeIndex.value + step), last)
}

function onTriggerKey(event: KeyboardEvent): void {
  if (open.value || props.disabled) return
  if (event.key === 'Enter' || event.key === ' ' || event.key === 'ArrowDown') {
    event.preventDefault()
    openPanel()
  }
}

/** 搜索框内：↓ 把焦点交给列表，Enter 直接选中当前高亮行。 */
function onSearchKey(event: KeyboardEvent): void {
  if (event.key === 'ArrowDown') {
    event.preventDefault()
    listRef.value?.focus()
    return
  }
  if (event.key === 'Enter') {
    event.preventDefault()
    const row = rows.value[activeIndex.value]
    if (row) pick(row.anchor)
    return
  }
  if (event.key === 'Escape') {
    event.preventDefault()
    // 面板已 Teleport 到 body：不拦住的话 Esc 会冒泡到 document，把外层浮层一起关掉
    event.stopPropagation()
    closePanel(true)
  }
}

function onListKey(event: KeyboardEvent): void {
  const current = rows.value[activeIndex.value]
  const actions: Record<string, () => void> = {
    ArrowDown: () => moveActive(1),
    ArrowUp: () => moveActive(-1),
    Home: () => { activeIndex.value = 0 },
    End: () => { activeIndex.value = rows.value.length - 1 },
    // 展开态再按 → 移入首个子节点，与 APG Tree View 一致
    ArrowRight: () => {
      if (!current?.childCount) return
      if (!current.expanded) toggleNode(current.anchor)
      else activeIndex.value = Math.min(activeIndex.value + 1, rows.value.length - 1)
    },
    // 展开态先折叠，已折叠则移回父节点
    ArrowLeft: () => {
      if (current?.childCount && current.expanded) toggleNode(current.anchor)
      else if (current && !current.whole && current.parent >= 0) activeIndex.value = current.parent
    },
    Enter: () => { if (current) pick(current.anchor) },
    ' ': () => { if (current) pick(current.anchor) },
    Escape: () => closePanel(true),
  }
  const action = actions[event.key]
  if (!action) return
  event.preventDefault()
  if (event.key === 'Escape') event.stopPropagation()
  action()
}

// 切换文档会换掉整份大纲：折叠状态与搜索词一并复位，避免沿用上篇文档的条件。
watch(
  () => props.headings,
  () => {
    query.value = ''
    resetExpanded()
  },
)

// 搜索收窄结果后把活动项夹回有效范围，不会指向越界行。
watch(rows, () => {
  const last = rows.value.length - 1
  if (activeIndex.value > last) activeIndex.value = last
})

// 活动项滚动到可视区。
watch(activeIndex, async () => {
  await nextTick()
  listRef.value?.querySelector<HTMLElement>(`[data-i="${activeIndex.value}"]`)?.scrollIntoView({ block: 'nearest' })
})

watch(
  () => props.disabled,
  (disabled) => {
    if (disabled) closePanel(false)
  },
)

/** document 级 Esc 兜底：焦点落在面板外时关闭。焦点在搜索框或列表上时由各自的键位处理关闭并拦住冒泡，走不到这里。 */
function onDocumentKey(event: KeyboardEvent): void {
  if (event.key === 'Escape' && open.value) {
    event.stopPropagation()
    closePanel(true)
  }
}

onMounted(() => document.addEventListener('keydown', onDocumentKey))
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onDocumentKey)
  // 面板开着就被卸载时也要让出栈位，否则外层浮层会一直收不到 Esc
  releaseLayer?.()
  releaseLayer = null
})

defineExpose({ focus: () => triggerRef.value?.focus() })
</script>

<template>
  <div class="qm-select">
    <button
      ref="triggerRef"
      type="button"
      class="qm-select-trigger"
      :class="{ open, 'is-empty': modelValue === null }"
      :disabled="disabled"
      :aria-label="ariaLabel || undefined"
      aria-haspopup="dialog"
      :aria-expanded="open"
      @click="openPanel"
      @keydown="onTriggerKey"
    >
      <!-- 路径超长时从头部裁切，末段必须留在可见区，否则无法确认选的是哪一支 -->
      <span class="qm-tree-path">
        <template v-for="(label, index) in selectedPath.ancestors" :key="`${index}-${label}`">
          <span class="qm-tree-path-ancestor">{{ label }}</span>
          <span class="qm-tree-path-sep" aria-hidden="true">›</span>
        </template>
        <span class="qm-tree-path-leaf">{{ selectedPath.leaf }}</span>
      </span>
      <svg class="qm-select-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="m6 9 6 6 6-6" />
      </svg>
    </button>
    <Teleport to="body">
      <div v-if="open" class="qm-scrim" :style="{ zIndex: PICKER_Z }" @pointerdown.self="closePanel(true)">
        <div class="qm-picker" role="dialog" aria-modal="true" :aria-label="ariaLabel || '选择小标题'">
          <div class="qm-picker-head">
            <h3>选择小标题</h3>
            <span class="qm-picker-sub">{{ sourceLabel || '当前文档' }} · {{ headings.length }} 节</span>
            <QmButton icon-only aria-label="关闭" @click="closePanel(true)">
              <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M4 4l8 8M12 4l-8 8" />
              </svg>
            </QmButton>
          </div>
          <div class="qm-picker-search">
            <input
              ref="searchRef"
              v-model="query"
              class="qm-input"
              type="text"
              spellcheck="false"
              placeholder="搜索标题，如 激活 / ReLU / 01.4"
              aria-label="搜索小标题"
              @keydown="onSearchKey"
            />
            <span v-if="query.trim()" class="qm-picker-count">{{ matchedCount }} 项匹配</span>
          </div>
          <div
            ref="listRef"
            class="qm-picker-body"
            role="tree"
            :aria-label="ariaLabel || '小标题'"
            :aria-activedescendant="rows.length ? rowDomId(activeIndex) : undefined"
            tabindex="-1"
            @keydown="onListKey"
          >
            <div
              v-for="(row, index) in rows"
              :key="row.whole ? '__whole' : row.anchor"
              :id="rowDomId(index)"
              class="qm-tree-row"
              :class="{ active: index === activeIndex }"
              :data-i="index"
              :data-rel="Math.min(row.depth, 3)"
              role="treeitem"
              :aria-level="row.depth + 1"
              :aria-expanded="row.childCount ? row.expanded : undefined"
              :aria-selected="row.whole ? modelValue === '' : row.anchor === modelValue"
              @mouseenter="activeIndex = index"
              @click="pick(row.anchor)"
            >
              <button
                v-if="row.childCount"
                type="button"
                class="qm-tree-tri"
                :aria-expanded="row.expanded"
                :aria-label="`${row.expanded ? '折叠' : '展开'} ${row.title}`"
                tabindex="-1"
                @click.stop="toggleNode(row.anchor)"
              >
                <svg class="qm-tree-glyph" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="m9 5 7 7-7 7" />
                </svg>
              </button>
              <span v-else class="qm-tree-tri-spacer" aria-hidden="true"></span>
              <span class="qm-tree-label" :style="{ paddingLeft: `${row.depth * INDENT}px` }">{{ row.title }}</span>
              <svg
                v-if="row.whole ? modelValue === '' : row.anchor === modelValue"
                class="qm-select-check"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.75"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true"
              >
                <path d="m5 12 5 5L19 7" />
              </svg>
            </div>
            <p v-if="rows.length === 1 && query.trim()" class="qm-picker-empty">没有匹配的标题</p>
          </div>
          <div class="qm-picker-foot">
            <span class="qm-picker-path">{{ selectedPathText }}</span>
            <span class="qm-picker-tip">点任意行即选中</span>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>
