<!-- 文档大纲：按实际标题层级建树，顶层可折叠并带筛选，点击条目定位到锚点并通知父级更新当前章节。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Heading } from '../api/types'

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

/** 大纲节点：顶层标题 + 其下全部更深层级标题。 */
interface OutlineNode {
  key: string
  title: string
  anchor: string
  level: number
  children: Heading[]
}

// 标题层级以源文为准：文档标题已由后端在中栏承载并从正文剥离，此处全量呈现。
const chapters = computed<Heading[]>(() => props.headings)

const minLevel = computed(() =>
  chapters.value.reduce((min, heading) => Math.min(min, heading.level), 9),
)

/**
 * 栈式建树：遇到层级不深于当前顶层的标题就另起顶层，其余并入最近顶层。
 * 不假设固定以 h2 分界——多章文档常用 h1 作大章，层级深浅需由数据决定。
 */
const tree = computed<OutlineNode[]>(() => {
  const out: OutlineNode[] = []
  for (const heading of chapters.value) {
    const last = out[out.length - 1]
    if (!last || heading.level <= last.level) {
      out.push({
        key: heading.anchor,
        title: heading.title,
        anchor: heading.anchor,
        level: heading.level,
        children: [],
      })
    } else {
      last.children.push(heading)
    }
  }
  return out
})

/** 过滤只收敛可见项，不改折叠状态；命中子项时保留顶层标题作上下文。 */
const visibleNodes = computed(() => {
  const keyword = query.value.trim().toLowerCase()
  if (!keyword) {
    return tree.value.map((node) => ({ ...node, open: !collapsed.value.has(node.key) }))
  }
  return tree.value
    .map((node) => {
      const hitSelf = node.title.toLowerCase().includes(keyword)
      const children = hitSelf
        ? node.children
        : node.children.filter((child) => child.title.toLowerCase().includes(keyword))
      return { ...node, children, open: true, visible: hitSelf || children.length > 0 }
    })
    .filter((node) => node.visible)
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

/** 顶层缩进按绝对层级差，保证 h1 大章与 h2 节之间仍有区分。 */
function topIndent(level: number): string {
  return `${Math.max(0, level - minLevel.value) * 16}px`
}

/**
 * 子项与父标题文字左缘（三角 9px + 间距 6px）对齐，每深一级加 16px；
 * 父级自身可能已有缩进（h2 作顶层时为 16px），需一并计入，否则会出现层级倒挂。
 */
function childIndent(parentLevel: number, level: number): string {
  const parentOffset = Math.max(0, parentLevel - minLevel.value) * 16
  return `${parentOffset + 15 + Math.max(0, level - parentLevel - 1) * 16}px`
}

/** 相对层级决定字号与字重，最多压到 3 档，避免深层过大落差。 */
function relOf(parentLevel: number, level: number): string {
  return String(Math.min(3, Math.max(1, level - parentLevel)))
}

function navigate(anchor: string): void {
  const target = document.getElementById(anchor)
  if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' })
  emit('navigate', anchor)
}

watch(collapsed, (value) => {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify([...value]))
  } catch {
    // 写入失败不影响本次会话
  }
})

// 跟随滚动时若当前章节落在折叠节点内，先展开该节点，否则高亮不可见。
watch(
  () => props.activeAnchor,
  (anchor) => {
    if (!anchor) return
    const node = tree.value.find(
      (item) => item.anchor === anchor || item.children.some((child) => child.anchor === anchor),
    )
    if (!node || !node.children.length || !collapsed.value.has(node.key)) return
    const next = new Set(collapsed.value)
    next.delete(node.key)
    collapsed.value = next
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
  </div>
  <div class="qm-pane" role="list" aria-label="文档大纲">
    <div v-for="node in visibleNodes" :key="node.key" class="qm-outline-grp" role="listitem">
      <button
        v-if="node.children.length"
        type="button"
        class="qm-outline-grp-head"
        :aria-expanded="node.open"
        :aria-level="node.level"
        :style="{ '--indent': topIndent(node.level) }"
        @click="toggle(node.key)"
      >
        <span class="tri" aria-hidden="true">▶</span>
        <span class="qm-outline-grp-title">{{ node.title }}</span>
        <span class="qm-outline-grp-count">{{ node.children.length }}</span>
      </button>
      <button
        v-else
        type="button"
        class="qm-outline-item"
        data-rel="0"
        :aria-level="node.level"
        :class="{ active: activeAnchor === node.anchor }"
        :aria-current="activeAnchor === node.anchor ? 'true' : undefined"
        :style="{ '--indent': topIndent(node.level) }"
        @click="navigate(node.anchor)"
      >{{ node.title }}</button>
      <div v-if="node.children.length" v-show="node.open" class="qm-outline-grp-body" role="group">
        <button
          v-for="heading in node.children"
          :key="heading.anchor"
          type="button"
          class="qm-outline-item"
          :data-rel="relOf(node.level, heading.level)"
          :aria-level="heading.level"
          :class="{ active: activeAnchor === heading.anchor }"
          :aria-current="activeAnchor === heading.anchor ? 'true' : undefined"
          :style="{ '--indent': childIndent(node.level, heading.level) }"
          @click="navigate(heading.anchor)"
        >{{ heading.title }}</button>
      </div>
    </div>
    <p v-if="!visibleNodes.length" class="qm-empty">
      {{ chapters.length ? '没有匹配的章节' : '文档暂无章节标题' }}
    </p>
  </div>
</template>
