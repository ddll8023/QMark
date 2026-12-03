<!-- 中栏：Markdown 源码编辑与预览切换，标题注入锚点 id，滚动时上报当前章节，切换时按锚点对齐两侧位置；大纲跳转按当前视图换算目标位置；预览态单击块即原位替换为同款排版的文本域就地编辑。 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { createMarkdown } from '../utils/markdown'
import type { Heading } from '../api/types'

const props = withDefaults(
  defineProps<{
    modelValue?: string
    headings?: Heading[]
    mode?: 'edit' | 'preview'
    /** 大纲跳转请求：token 让连续点击同一章也能触发一次定位。 */
    focus?: { anchor: string; token: number } | null
  }>(),
  { modelValue: '', headings: () => [], mode: 'edit', focus: null },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  navigate: [anchor: string]
  'visible-anchor': [anchor: string]
}>()

const markdown = createMarkdown()

// 给块级起点 token 打上源码行范围，供预览里单击定位要编辑的块；闭合 token 无 map，跳过。
const renderToken = markdown.renderer.renderToken.bind(markdown.renderer)
markdown.renderer.renderToken = (tokens, index, options) => {
  const token = tokens[index]
  if (token.map && token.block && token.nesting !== -1) {
    token.attrSet('data-line', `${token.map[0]},${token.map[1]}`)
  }
  return renderToken(tokens, index, options)
}

const canvasRef = ref<HTMLDivElement | null>(null)
const previewRef = ref<HTMLElement | null>(null)
const textareaRef = ref<HTMLTextAreaElement | null>(null)
const html = ref('')
let scrollFrame = 0
let lastAnchor: string | null = null
/** 切换模式时记录的位置：编辑与预览是两个不同的滚动容器，必须跨视图换算。 */
let pendingRestore: ViewPosition | null = null

/** 阅读位置的定位方式：章节内比例 / 首个标题之前 / 全篇进度兜底。 */
type PositionKind = 'section' | 'prelude' | 'progress'

/** 阅读位置：kind 决定 ratio 与 anchor 的语义。 */
interface ViewPosition {
  kind: PositionKind
  anchor: string | null
  ratio: number
  /** 全篇滚动进度，仅在章节无法对应时使用。 */
  progress: number
}

/** 章节纵向位置表：tops 与 props.headings 一一对应，end 为正文末尾。 */
interface Layout {
  tops: number[]
  end: number
}

const HEADING_LINE_RE = /^#{1,6}\s+\S/
const FENCE_LINE_RE = /^\s*(```+|~~~+)/

function render(): void {
  // 锚点标记是持久化元数据：置空而非删行，否则行号偏移会让块的 data-line 与源码对不上。
  const source = (props.modelValue || '').replace(/^[ \t]*<!--\s*qmark-anchor:[^>]*-->[ \t]*$/gm, '')
  html.value = markdown.render(source)
  nextTick(() => {
    const root = previewRef.value
    if (root) {
      const titles = root.querySelectorAll('h1, h2, h3, h4, h5, h6')
      props.headings.forEach((heading, index) => {
        const element = titles[index] as HTMLElement | undefined
        if (element) element.id = heading.anchor
      })
    }
    // 锚点 id 就位后再回填位置，预览态才有可用的标题坐标。
    const pending = pendingRestore
    pendingRestore = null
    if (pending) applyPosition(pending)
  })
}

/**
 * 捕获必须早于重建渲染：flush 'pre' 且先于下方 render 监视器声明，
 * 此时 DOM 仍是切换前的视图，才能量到旧视图的滚动位置。
 */
watch(
  () => props.mode,
  () => {
    pendingRestore = capturePosition()
  },
  { flush: 'pre' },
)

watch(() => [props.modelValue, props.headings, props.mode], render, { immediate: true, deep: true })

/** 按后端 outline 的规则扫描源码标题行号，顺序与 props.headings 一致。 */
function headingLines(source: string): number[] {
  const lines: number[] = []
  let fence = ''
  source.split('\n').forEach((line, index) => {
    const fenceMatch = FENCE_LINE_RE.exec(line)
    if (fenceMatch) {
      const marker = fenceMatch[1].slice(0, 3)
      if (!fence) fence = marker
      else if (marker === fence) fence = ''
      return
    }
    if (!fence && HEADING_LINE_RE.test(line)) lines.push(index)
  })
  return lines
}

/** 取章节起点到下一章节起点的距离，末章延到正文末尾。 */
function sectionEnd(layout: Layout, index: number): number {
  const start = layout.tops[index]
  const next = layout.tops[index + 1]
  return next === undefined ? Math.max(layout.end, start + 1) : Math.max(next, start + 1)
}

/**
 * 文本域不暴露标题子元素，用同宽同字体的隐藏镜像排版源码，
 * 再用 Range 取每个标题首字符的位置，得到编辑态的章节位置表。
 */
function sourceLayout(textarea: HTMLTextAreaElement, lines: number[]): Layout | null {
  const style = getComputedStyle(textarea)
  const width = textarea.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
  const source = textarea.value
  if (width <= 0 || !source) return null
  const padTop = parseFloat(style.paddingTop)
  const mirror = document.createElement('div')
  Object.assign(mirror.style, {
    position: 'fixed',
    top: '0',
    left: '-10000px',
    width: `${width}px`,
    visibility: 'hidden',
    whiteSpace: 'pre-wrap',
    overflowWrap: 'break-word',
    fontFamily: style.fontFamily,
    fontSize: style.fontSize,
    fontWeight: style.fontWeight,
    fontStyle: style.fontStyle,
    letterSpacing: style.letterSpacing,
    lineHeight: style.lineHeight,
  })
  mirror.textContent = source
  document.body.appendChild(mirror)
  try {
    const node = mirror.firstChild
    if (!node) return null
    const base = mirror.getBoundingClientRect().top
    const starts: number[] = []
    let offset = 0
    source.split('\n').forEach((line) => {
      starts.push(offset)
      offset += line.length + 1
    })
    const range = document.createRange()
    const tops = lines.map((line) => {
      const at = starts[line] ?? 0
      range.setStart(node, at)
      range.setEnd(node, Math.min(at + 1, source.length))
      return range.getBoundingClientRect().top - base + padTop
    })
    return { tops, end: mirror.getBoundingClientRect().height + padTop }
  } finally {
    mirror.remove()
  }
}

/** 预览态章节位置表；标题 id 尚未写入时返回 null，交由进度兜底。 */
function previewLayout(): Layout | null {
  const canvas = canvasRef.value
  if (!canvas) return null
  const base = canvas.getBoundingClientRect().top - canvas.scrollTop
  const tops: number[] = []
  for (const heading of props.headings) {
    const element = document.getElementById(heading.anchor)
    if (!element || !canvas.contains(element)) return null
    tops.push(element.getBoundingClientRect().top - base)
  }
  return { tops, end: canvas.scrollHeight }
}

/** 读取当前视图的阅读位置；章节表缺失（如标题改动尚未保存）时只回落到全篇进度。 */
function capturePosition(): ViewPosition | null {
  const canvas = canvasRef.value
  if (!canvas) return null
  // 以 DOM 为准判断视图：捕获发生在 props 已更新、DOM 尚未重建的时机。
  const textarea = textareaRef.value
  const scroller: HTMLElement = textarea ?? canvas
  const top = scroller.scrollTop
  const progress = top / Math.max(1, scroller.scrollHeight - scroller.clientHeight)
  const layout = textarea ? sourceLayout(textarea, headingLines(textarea.value)) : previewLayout()
  if (!layout || !layout.tops.length || layout.tops.length !== props.headings.length) {
    return { kind: 'progress', anchor: null, ratio: 0, progress }
  }
  let index = -1
  layout.tops.forEach((value, position) => {
    if (value <= top) index = position
  })
  // 首个标题之前（含前言）按标题前区域的比例还原，避免直接跳到首个章节起点。
  if (index < 0) {
    return { kind: 'prelude', anchor: null, ratio: layout.tops[0] > 0 ? top / layout.tops[0] : 0, progress }
  }
  const start = layout.tops[index]
  const ratio = (top - start) / Math.max(1, sectionEnd(layout, index) - start)
  return {
    kind: 'section',
    anchor: props.headings[index].anchor,
    ratio: Math.min(1, Math.max(0, ratio)),
    progress,
  }
}

/** 把阅读位置回填到当前视图：先定位章节起点，再按比例推进章节内偏移。 */
function applyPosition(position: ViewPosition): void {
  const canvas = canvasRef.value
  if (!canvas) return
  const textarea = textareaRef.value
  // 编辑态由文本域自身滚动：画布回到顶端，避免残留预览态累计的滚动量。
  if (textarea) canvas.scrollTop = 0
  const scroller: HTMLElement = textarea ?? canvas
  const max = Math.max(0, scroller.scrollHeight - scroller.clientHeight)
  const layout = textarea ? sourceLayout(textarea, headingLines(textarea.value)) : previewLayout()
  const matched = layout !== null && layout.tops.length === props.headings.length ? layout : null
  let target: number | null = null
  if (matched && position.kind === 'section') {
    const index = props.headings.findIndex((item) => item.anchor === position.anchor)
    if (index >= 0) {
      const start = matched.tops[index]
      target = start + position.ratio * (sectionEnd(matched, index) - start)
    }
  } else if (matched && position.kind === 'prelude') {
    target = position.ratio * matched.tops[0]
  }
  scroller.scrollTop = Math.min(Math.max(0, target ?? position.progress * max), max)
}

function onInput(event: Event): void {
  const target = event.target as HTMLTextAreaElement | null
  emit('update:modelValue', target?.value ?? '')
}

/**
 * 大纲跳转：预览态把标题元素滚到画布顶端；编辑态文本域没有标题元素，
 * 用同宽镜像量出源码行位置后设置文本域自身的滚动量。
 */
function scrollToAnchor(anchor: string): void {
  const canvas = canvasRef.value
  if (!canvas) return
  const textarea = textareaRef.value
  if (!textarea) {
    const element = document.getElementById(anchor)
    if (element && canvas.contains(element)) element.scrollIntoView({ behavior: 'smooth', block: 'start' })
    return
  }
  const lines = headingLines(textarea.value)
  const index = sourceHeadingIndex(anchor, textarea.value, lines)
  if (index < 0) return
  const top = sourceLayout(textarea, lines)?.tops[index]
  if (top === undefined) return
  // 编辑态由文本域自身滚动：画布先回顶端，避免与残留位移叠加。
  canvas.scrollTop = 0
  textarea.scrollTop = Math.max(0, top - 8)
}

/** 锚点在源码标题序列里的序号：先按标题文字对齐，草稿改过标题时再退回锚点序号。 */
function sourceHeadingIndex(anchor: string, source: string, lines: number[]): number {
  const position = props.headings.findIndex((item) => item.anchor === anchor)
  if (position < 0) return -1
  const rows = source.split('\n')
  const target = props.headings[position].title.trim()
  const matched = lines.findIndex(
    (line) => (rows[line] || '').replace(/^#{1,6}\s+/, '').trim() === target,
  )
  if (matched >= 0) return matched
  return position < lines.length ? position : -1
}

watch(
  () => props.focus?.token,
  async () => {
    if (!props.focus) return
    // 预览态的标题 id 在渲染后的 nextTick 才写入，等 DOM 就位再定位。
    await nextTick()
    scrollToAnchor(props.focus.anchor)
  },
)

/** 预览态单击：命中链接则跳转，否则把该块就地换成同款排版的文本域编辑源码。 */
function onPreviewClick(event: MouseEvent): void {
  const target = event.target as HTMLElement | null
  if (!target) return
  const link = target.closest('a[href]')
  if (link) {
    const href = link.getAttribute('href') || ''
    if (href.startsWith('#')) {
      event.preventDefault()
      emit('navigate', decodeURIComponent(href.slice(1)))
    }
    return
  }
  openBlockEdit(target)
}

/** 就地编辑中的块：源码行范围、被替换的原节点与替身文本域。 */
interface BlockEdit {
  start: number
  end: number
  node: HTMLElement
  input: HTMLTextAreaElement
}

const editingBlock = ref<BlockEdit | null>(null)

/** 取块的排版来源：代码块的等宽字体落在子级 `code` 上，其余取自身。 */
function paintSource(block: HTMLElement): HTMLElement {
  return block.tagName === 'PRE' ? (block.querySelector('code') ?? block) : block
}

/**
 * 把块原位换成 textarea：不覆盖、不做绝对定位，下方内容随编辑高度自然让位。
 * 字体、字号、行高、颜色与外边距全部拷贝自原块，避免进入编辑的瞬间跳版。
 */
function openBlockEdit(target: HTMLElement): void {
  if (editingBlock.value) commitBlock()
  const block = target.closest<HTMLElement>('[data-line]')
  if (!block || !previewRef.value) return
  const [start, end] = (block.dataset.line || '').split(',').map(Number)
  const lines = (props.modelValue || '').split('\n')
  const stop = Math.min(Number.isFinite(end) ? end : 0, lines.length)
  if (!Number.isFinite(start) || stop <= start) return

  const paint = getComputedStyle(paintSource(block))
  const own = getComputedStyle(block)
  const box = block.getBoundingClientRect()
  const parent = block.parentElement
  const parentStyle = parent ? getComputedStyle(parent) : null
  const parentLeft = parent && parentStyle
    ? parent.getBoundingClientRect().left + parseFloat(parentStyle.paddingLeft)
    : box.left

  const input = document.createElement('textarea')
  input.className = 'qm-block-edit'
  input.value = lines.slice(start, stop).join('\n')
  input.spellcheck = false
  input.setAttribute('aria-label', '就地编辑当前段落源码')
  input.style.fontFamily = paint.fontFamily
  input.style.fontSize = paint.fontSize
  input.style.fontWeight = paint.fontWeight
  input.style.lineHeight = paint.lineHeight
  input.style.letterSpacing = paint.letterSpacing
  input.style.color = paint.color
  input.style.marginTop = own.marginTop
  input.style.marginBottom = own.marginBottom
  input.style.marginLeft = `${Math.max(0, box.left - parentLeft)}px`
  input.style.width = `${box.width}px`
  input.style.minHeight = `${box.height}px`

  block.replaceWith(input)
  editingBlock.value = { start, end: stop, node: block, input }
  input.addEventListener('input', onBlockInput)
  input.addEventListener('blur', commitBlock)
  input.addEventListener('keydown', onBlockKeydown)
  input.focus()
  input.setSelectionRange(input.value.length, input.value.length)
  fitBlockHeight(input)
}

/** 文本域撑到内容高度；最小高度由原块高度兜底。 */
function fitBlockHeight(input: HTMLTextAreaElement): void {
  input.style.height = 'auto'
  input.style.height = `${input.scrollHeight}px`
}

function onBlockInput(event: Event): void {
  const input = event.target as HTMLTextAreaElement | null
  if (!editingBlock.value || !input) return
  fitBlockHeight(input)
}

/** Enter 提交、Shift+Enter 段内换行；输入法组合中的回车不算提交。 */
function onBlockKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    event.preventDefault()
    cancelBlock()
    return
  }
  if (event.key !== 'Enter' || event.isComposing) return
  if (!event.shiftKey) {
    event.preventDefault()
    commitBlock()
  }
}

/** 退出编辑：解绑监听、按需还原原节点，返回文本域里的最新源码。 */
function leaveBlock(restore: boolean): { start: number; end: number; text: string } | null {
  const block = editingBlock.value
  if (!block) return null
  editingBlock.value = null
  const { input, node } = block
  input.removeEventListener('input', onBlockInput)
  input.removeEventListener('blur', commitBlock)
  input.removeEventListener('keydown', onBlockKeydown)
  const text = input.value
  // 外部改动后 Vue 已重设 innerHTML，此时文本域已脱离文档，不能再做 replaceWith。
  if (restore && input.isConnected) input.replaceWith(node)
  return { start: block.start, end: block.end, text }
}

/** 提交：按行范围替换源码片段，并沿用阅读位置的记住与回填，避免整页跳动。 */
function commitBlock(): void {
  const left = leaveBlock(true)
  if (!left) return
  const lines = (props.modelValue || '').split('\n')
  const value = [...lines.slice(0, left.start), ...left.text.split('\n'), ...lines.slice(left.end)].join('\n')
  if (value === (props.modelValue || '')) return
  pendingRestore = capturePosition()
  emit('update:modelValue', value)
}

/** Esc 放弃：还原原块，不写回草稿。 */
function cancelBlock(): void {
  leaveBlock(true)
}

/**
 * 块编辑期间按 ⌘/Ctrl+S：必须在窗口级保存监听之前提交，
 * 否则保存读到的是尚未回写的 draft，正在编辑的这一块会丢。
 */
function onSaveKeydown(event: KeyboardEvent): void {
  if (!editingBlock.value) return
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 's') commitBlock()
}

/** 取最后一个顶端越过参考线的标题作为当前章节；rAF 合并连续滚动事件。 */
function measureVisibleAnchor(): void {
  const root = canvasRef.value
  if (!root) return
  // 一级标题不参与章节高亮：它与中栏标题同义，没有独立章节语义。
  const titles = [...root.querySelectorAll<HTMLElement>('h2, h3, h4, h5, h6')].filter((element) => element.id)
  if (!titles.length) return
  const line = root.getBoundingClientRect().top + 24
  let current: string | null = null
  titles.forEach((element) => {
    if (element.getBoundingClientRect().top <= line) current = element.id
  })
  const anchor = current || titles[0].id
  if (anchor === lastAnchor) return
  lastAnchor = anchor
  emit('visible-anchor', anchor)
}

function onScroll(): void {
  if (scrollFrame) return
  scrollFrame = requestAnimationFrame(() => {
    scrollFrame = 0
    measureVisibleAnchor()
  })
}

watch(
  () => props.mode,
  (mode) => {
    // 切走前先提交，原位替换的文本域随视图销毁不会再派发 blur。
    if (editingBlock.value) commitBlock()
    // 编辑态没有可测量的标题位置，保持上一次高亮即可；回填位置在本轮渲染之后完成，此处测量的是回填结果。
    if (mode === 'preview') {
      lastAnchor = null
      nextTick(measureVisibleAnchor)
    }
  },
)

// 外部改动（切换文档、保存回填）会让行范围失效：还原节点并收起，避免编辑态残留。
watch(
  () => props.modelValue,
  () => {
    if (editingBlock.value) leaveBlock(true)
  },
)

// 捕获阶段抢在视图层的 ⌘S 之前提交块编辑，保证保存拿到完整草稿。
onMounted(() => window.addEventListener('keydown', onSaveKeydown, true))

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onSaveKeydown, true)
  if (scrollFrame) cancelAnimationFrame(scrollFrame)
  // 卸载时文本域随视图一起销毁，只需解绑监听，不再还原节点。
  if (editingBlock.value) leaveBlock(false)
})
</script>

<template>
  <div ref="canvasRef" class="qm-canvas" :class="{ 'is-edit': props.mode === 'edit' }" @scroll.passive="onScroll">
    <textarea
      v-if="props.mode === 'edit'"
      ref="textareaRef"
      class="qm-editor"
      :value="props.modelValue"
      aria-label="Markdown 源码编辑区"
      placeholder="从这里开始写…支持 Markdown 与 $...$ 公式"
      spellcheck="false"
      @input="onInput"
    ></textarea>
    <article
      v-else
      ref="previewRef"
      class="qm-preview"
      aria-label="文档预览"
      @click="onPreviewClick"
      v-html="html"
    ></article>
  </div>
</template>
