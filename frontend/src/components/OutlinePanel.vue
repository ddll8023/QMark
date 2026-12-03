<!-- 文档大纲：按实际标题层级递归建树，任意层级只要有子节都带收起/展开；三角只控制折叠，点击标题通知父级定位；筛选行右侧另有批量折叠开关。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Heading } from '../api/types'
import QmButton from './QmButton.vue'
import QmTooltip from './QmTooltip.vue'

const props = withDefaults(
  defineProps<{
    headings?: Heading[]
    activeAnchor?: string | null
  }>(),
  { headings: () => [], activeAnchor: null },
)

const emit = defineEmits<{ navigate: [anchor: string] }>()

/** 折叠状态按锚点持久化：标题改字不影响，与章节身份保持一致。 */
const STORAGE_KEY = 'qmark.outline.collapsed'

const query = ref('')
const collapsed = ref<Set<string>>(loadCollapsed())

/** 大纲节点：标题本身 + 其下更深的标题，层级关系由源文标题级别决定。 */
interface OutlineNode {
  anchor: string
  title: string
  level: number
  children: OutlineNode[]
}

/** 渲染行：树按折叠与筛选展平后的可见序列。 */
interface OutlineRow {
  node: OutlineNode
  rel: number
  open: boolean
  indent: string
}

// 标题层级以源文为准：文档标题已由后端在中栏承载并从正文剥离，此处全量呈现。
const chapters = computed<Heading[]>(() => props.headings)

const minLevel = computed(() =>
  chapters.value.reduce((min, heading) => Math.min(min, heading.level), 9),
)

/**
 * 栈式建树：弹出的判定是「不深于当前栈顶」即回到其父级，因此不假设固定以 h2 分界，
 * 多章文档用 h1 作大章、小节再分 h3/h4 都能得到正确父子关系。
 */
const tree = computed<OutlineNode[]>(() => {
  const roots: OutlineNode[] = []
  const stack: OutlineNode[] = []
  for (const heading of chapters.value) {
    const node: OutlineNode = {
      anchor: heading.anchor,
      title: heading.title,
      level: heading.level,
      children: [],
    }
    while (stack.length && stack[stack.length - 1].level >= heading.level) stack.pop()
    const parent = stack[stack.length - 1]
    if (parent) parent.children.push(node)
    else roots.push(node)
    stack.push(node)
  }
  return roots
})

/** 保留命中项与其祖先链；自身命中时保留全部子节，保持筛选结果仍是完整章节。 */
function filterTree(nodes: OutlineNode[], keyword: string): OutlineNode[] {
  const out: OutlineNode[] = []
  for (const node of nodes) {
    if (node.title.toLowerCase().includes(keyword)) {
      out.push(node)
      continue
    }
    const children = filterTree(node.children, keyword)
    if (children.length) out.push({ ...node, children })
  }
  return out
}

/** 每层 16px 缩进，三角槽位对所有行等宽占位，保证同层有无子节时文字仍对齐。 */
function indentOf(level: number): string {
  return `${Math.max(0, level - minLevel.value) * 16}px`
}

/** 展平可见行：无筛选时按折叠状态，有筛选时强制展开命中路径。 */
const rows = computed<OutlineRow[]>(() => {
  const keyword = query.value.trim().toLowerCase()
  const out: OutlineRow[] = []
  const walk = (nodes: OutlineNode[]): void => {
    for (const node of nodes) {
      const open = keyword ? true : !collapsed.value.has(node.anchor)
      out.push({
        node,
        rel: Math.min(3, Math.max(0, node.level - minLevel.value)),
        open,
        indent: indentOf(node.level),
      })
      if (node.children.length && open) walk(node.children)
    }
  }
  walk(keyword ? filterTree(tree.value, keyword) : tree.value)
  return out
})

function loadCollapsed(): Set<string> {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    const parsed: unknown = raw ? JSON.parse(raw) : []
    if (!Array.isArray(parsed)) return new Set()
    return new Set(parsed.filter((item): item is string => typeof item === 'string'))
  } catch {
    // 隐私模式或存储被禁用时按全展开处理
    return new Set()
  }
}

function toggle(key: string): void {
  const next = new Set(collapsed.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  collapsed.value = next
}

/** 带子节的锚点：批量收起只作用于这些节点，按钮禁用态也据它判断。 */
const branchKeys = computed<string[]>(() => {
  const keys: string[] = []
  const walk = (nodes: OutlineNode[]): void => {
    for (const node of nodes) {
      if (!node.children.length) continue
      keys.push(node.anchor)
      walk(node.children)
    }
  }
  walk(tree.value)
  return keys
})

/** 是否已全收起：决定单个批量按钮显示的动作（收起 / 展开），没有子节时恒为假。 */
const allCollapsed = computed<boolean>(
  () => branchKeys.value.length > 0 && branchKeys.value.every((key) => collapsed.value.has(key)),
)

/** 筛选期间行恒展开，批量折叠不产生可见效果，按钮置灰避免点了没反应。 */
const filtering = computed<boolean>(() => query.value.trim().length > 0)

/** 批量折叠开关：已全收起时一键展开，否则一键收起全部带子节的层级。 */
function toggleAll(): void {
  collapsed.value = allCollapsed.value ? new Set() : new Set(branchKeys.value)
}

/** 锚点所在的折叠祖先链：深层章节被折叠时，任何一层都可能遮挡它。 */
function ancestorKeys(anchor: string): string[] {
  const keys: string[] = []
  const walk = (nodes: OutlineNode[]): boolean => {
    for (const node of nodes) {
      if (node.anchor === anchor) return true
      if (walk(node.children)) {
        if (node.children.length) keys.push(node.anchor)
        return true
      }
    }
    return false
  }
  walk(tree.value)
  return keys
}

/** 只上报锚点，滚动由正文组件按当前视图（源码 / 预览）换算，大纲不直接操作 DOM。 */
function navigate(anchor: string): void {
  emit('navigate', anchor)
}

watch(collapsed, (value) => {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify([...value]))
  } catch {
    // 写入失败不影响本次会话
  }
})

// 跟随滚动时若当前章节被任一层折叠遮挡，先展开整条祖先链，否则高亮不可见。
watch(
  () => props.activeAnchor,
  (anchor) => {
    if (!anchor) return
    const keys = ancestorKeys(anchor)
    if (!keys.length) return
    const next = new Set(collapsed.value)
    let changed = false
    for (const key of keys) {
      if (next.delete(key)) changed = true
    }
    if (changed) collapsed.value = next
  },
)
</script>

<template>
  <div class="qm-panel-head">
    <span class="qm-list-scope">大纲</span>
    <span class="qm-list-count">{{ chapters.length }}</span>
  </div>
  <div class="qm-outline-filter">
    <input v-model="query" type="search" placeholder="筛选章节…" aria-label="筛选章节" />
    <QmTooltip :text="allCollapsed ? '全部展开' : '全部收起'">
      <QmButton
        icon-only
        :aria-label="allCollapsed ? '全部展开' : '全部收起'"
        :disabled="filtering || !branchKeys.length"
        @click="toggleAll"
      >
        <svg v-if="allCollapsed" class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
          <path d="M4.6 8.8 8 12.2l3.4-3.4" />
          <path d="M4.6 3.8 8 7.2l3.4-3.4" />
        </svg>
        <svg v-else class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
          <path d="M4.6 7.2 8 3.8l3.4 3.4" />
          <path d="M4.6 12.2 8 8.8l3.4 3.4" />
        </svg>
      </QmButton>
    </QmTooltip>
  </div>
  <div class="qm-pane" role="list" aria-label="文档大纲">
    <div
      v-for="row in rows"
      :key="row.node.anchor"
      class="qm-outline-row"
      :class="{ active: activeAnchor === row.node.anchor }"
      :data-rel="row.rel"
      :aria-level="row.node.level"
      :style="{ '--indent': row.indent }"
      role="listitem"
    >
      <button
        v-if="row.node.children.length"
        type="button"
        class="qm-outline-tri"
        :aria-expanded="row.open"
        :aria-label="row.open ? '收起子节' : '展开子节'"
        @click.stop="toggle(row.node.anchor)"
      ><span class="tri" aria-hidden="true">▶</span></button>
      <span v-else class="qm-outline-tri is-empty" aria-hidden="true"></span>
      <button
        type="button"
        class="qm-outline-label"
        :aria-current="activeAnchor === row.node.anchor ? 'true' : undefined"
        @click="navigate(row.node.anchor)"
      >
        <span class="qm-outline-title">{{ row.node.title }}</span>
        <span v-if="row.node.children.length" class="qm-outline-count">{{ row.node.children.length }}</span>
      </button>
    </div>
    <p v-if="!rows.length" class="qm-empty">
      {{ chapters.length ? '没有匹配的章节' : '文档暂无章节标题' }}
    </p>
  </div>
</template>
