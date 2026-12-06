<!-- 中栏正文：基于 CodeMirror 6 的实时预览（连续直编）与纯源码编辑器，外加 markdown-it 纯净阅读视图；支持行号与空行标记、格式化微工具条、大纲双向定位与锚点注释原子隐藏。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Compartment, EditorState, RangeSetBuilder } from '@codemirror/state'
import type { Extension } from '@codemirror/state'
import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands'
import { markdown as markdownLang } from '@codemirror/lang-markdown'
import {
  Decoration,
  EditorView,
  ViewPlugin,
  WidgetType,
  keymap,
  lineNumbers,
} from '@codemirror/view'
import type { DecorationSet, ViewUpdate } from '@codemirror/view'
import { createMarkdown } from '../utils/markdown'
import type { Heading } from '../api/types'

export type EditorMode = 'live' | 'source' | 'read'

const props = withDefaults(
  defineProps<{
    modelValue?: string
    headings?: Heading[]
    mode?: EditorMode
    showLineNumbers?: boolean
    /** 大纲跳转请求：token 让连续点击同一章也能触发一次定位。 */
    focus?: { anchor: string; token: number } | null
  }>(),
  { modelValue: '', headings: () => [], mode: 'live', showLineNumbers: true, focus: null },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  navigate: [anchor: string]
  'visible-anchor': [anchor: string]
}>()

const md = createMarkdown()
const cmHostRef = ref<HTMLDivElement | null>(null)
const previewRef = ref<HTMLElement | null>(null)
const html = ref('')

let view: EditorView | null = null
let syncingExternal = false
let scrollFrame = 0
let lastAnchor: string | null = null

const gutterComp = new Compartment()
const liveComp = new Compartment()
const anchorComp = new Compartment()

const ANCHOR_LINE_RE = /^[ \t]*<!--\s*qmark-anchor:[^>]*-->[ \t]*$/
const HEADING_LINE_RE = /^(#{1,6})\s+\S/
const FENCE_LINE_RE = /^\s*(```+|~~~+)/

const isEditing = computed<boolean>(() => props.mode === 'live' || props.mode === 'source')

/** 小部件：任务列表复选框，点击直接切换源文 [ ] / [x]。 */
class TaskCheckboxWidget extends WidgetType {
  constructor(
    readonly checked: boolean,
    readonly lineFrom: number,
  ) {
    super()
  }

  override eq(other: TaskCheckboxWidget): boolean {
    return other.checked === this.checked && other.lineFrom === this.lineFrom
  }

  toDOM(editorView: EditorView): HTMLElement {
    const box = document.createElement('button')
    box.type = 'button'
    box.className = `qm-cm-task${this.checked ? ' is-done' : ''}`
    box.setAttribute('aria-label', this.checked ? '标记为未完成' : '标记为已完成')
    box.textContent = this.checked ? '✓' : ''
    box.addEventListener('mousedown', (event) => {
      event.preventDefault()
      const line = editorView.state.doc.lineAt(this.lineFrom)
      const match = /^(\s*[-*]\s+\[)( |x|X)(\])/.exec(line.text)
      if (!match) return
      const markFrom = line.from + match[1].length
      const nextMark = this.checked ? ' ' : 'x'
      editorView.dispatch({ changes: { from: markFrom, to: markFrom + 1, insert: nextMark } })
    })
    return box
  }

  override ignoreEvent(): boolean {
    return true
  }
}

/** 小部件：无序列表圆点。 */
class BulletWidget extends WidgetType {
  override eq(): boolean {
    return true
  }

  toDOM(): HTMLElement {
    const dot = document.createElement('span')
    dot.className = 'qm-cm-bullet'
    dot.textContent = '•'
    return dot
  }
}

/** 小部件：围栏代码块顶栏（语言标签 + 一键复制）。 */
class CodeFenceWidget extends WidgetType {
  constructor(
    readonly lang: string,
    readonly startLine: number,
  ) {
    super()
  }

  override eq(other: CodeFenceWidget): boolean {
    return other.lang === this.lang && other.startLine === this.startLine
  }

  toDOM(editorView: EditorView): HTMLElement {
    const bar = document.createElement('div')
    bar.className = 'qm-cm-fence-bar'
    const label = document.createElement('span')
    label.textContent = this.lang || 'code'
    const copy = document.createElement('button')
    copy.type = 'button'
    copy.className = 'qm-cm-fence-copy'
    copy.textContent = '复制'
    copy.addEventListener('mousedown', (event) => {
      event.preventDefault()
      const doc = editorView.state.doc
      const buf: string[] = []
      for (let ln = this.startLine + 1; ln <= doc.lines; ln += 1) {
        const text = doc.line(ln).text
        if (FENCE_LINE_RE.test(text)) break
        buf.push(text)
      }
      navigator.clipboard?.writeText(buf.join('\n')).catch(() => undefined)
      copy.textContent = '已复制'
      window.setTimeout(() => {
        copy.textContent = '复制'
      }, 1400)
    })
    bar.append(label, copy)
    return bar
  }

  override ignoreEvent(): boolean {
    return true
  }
}

/** 原子隐藏 <!-- qmark-anchor: uuid --> 标记行，保证大纲锚点不干扰写作且不被误删。 */
const anchorHidePlugin = ViewPlugin.fromClass(
  class {
    decorations: DecorationSet
    constructor(editorView: EditorView) {
      this.decorations = this.build(editorView)
    }
    update(update: ViewUpdate): void {
      if (update.docChanged || update.viewportChanged) {
        this.decorations = this.build(update.view)
      }
    }
    build(editorView: EditorView): DecorationSet {
      const builder = new RangeSetBuilder<Decoration>()
      const doc = editorView.state.doc
      for (const { from, to } of editorView.visibleRanges) {
        let ln = doc.lineAt(from).number
        const endLn = doc.lineAt(to).number
        while (ln <= endLn) {
          const line = doc.line(ln)
          if (ANCHOR_LINE_RE.test(line.text)) {
            builder.add(line.from, line.from, Decoration.line({ class: 'qm-cm-anchor-line' }))
            if (line.length > 0) builder.add(line.from, line.to, Decoration.replace({}))
          }
          ln += 1
        }
      }
      return builder.finish()
    }
  },
  { decorations: (v) => v.decorations },
)

/** 计算当前选区覆盖的行号集合：光标所在行自动显露原始 Markdown 源码。 */
function activeLineSet(state: EditorState): Set<number> {
  const set = new Set<number>()
  for (const range of state.selection.ranges) {
    const start = state.doc.lineAt(range.from).number
    const end = state.doc.lineAt(range.to).number
    for (let ln = start; ln <= end; ln += 1) set.add(ln)
  }
  return set
}

/** 对非激活行的行内 Markdown 语法应用实时预览装饰。 */
function decorateInline(
  lineFrom: number,
  text: string,
  items: { from: number; to: number; deco: Decoration }[],
): void {
  const pushPair = (mFrom: number, mTo: number, len: number, cls: string) => {
    items.push({ from: mFrom, to: mFrom + len, deco: Decoration.replace({}) })
    items.push({ from: mFrom + len, to: mTo - len, deco: Decoration.mark({ class: cls }) })
    items.push({ from: mTo - len, to: mTo, deco: Decoration.replace({}) })
  }

  for (const m of text.matchAll(/`([^`]+)`/g)) {
    if (m.index === undefined) continue
    pushPair(lineFrom + m.index, lineFrom + m.index + m[0].length, 1, 'qm-cm-inline-code')
  }
  for (const m of text.matchAll(/\*\*([^*]+)\*\*/g)) {
    if (m.index === undefined) continue
    pushPair(lineFrom + m.index, lineFrom + m.index + m[0].length, 2, 'qm-cm-strong')
  }
  for (const m of text.matchAll(/(?<!\*)\*([^*]+)\*(?!\*)/g)) {
    if (m.index === undefined) continue
    pushPair(lineFrom + m.index, lineFrom + m.index + m[0].length, 1, 'qm-cm-em')
  }
  for (const m of text.matchAll(/\[([^\]]+)\]\(([^)]+)\)/g)) {
    if (m.index === undefined) continue
    const start = lineFrom + m.index
    const labelLen = m[1].length
    items.push({ from: start, to: start + 1, deco: Decoration.replace({}) })
    items.push({ from: start + 1, to: start + 1 + labelLen, deco: Decoration.mark({ class: 'qm-cm-link' }) })
    items.push({ from: start + 1 + labelLen, to: start + m[0].length, deco: Decoration.replace({}) })
  }
}

/** 实时预览装饰插件：非光标行渲染排版，光标移入立即显露源码。 */
const livePreviewPlugin = ViewPlugin.fromClass(
  class {
    decorations: DecorationSet
    constructor(editorView: EditorView) {
      this.decorations = this.build(editorView)
    }
    update(update: ViewUpdate): void {
      if (update.docChanged || update.selectionSet || update.viewportChanged) {
        this.decorations = this.build(update.view)
      }
    }
    build(editorView: EditorView): DecorationSet {
      const doc = editorView.state.doc
      const active = activeLineSet(editorView.state)
      const items: { from: number; to: number; deco: Decoration }[] = []

      // 扫描围栏代码块状态（从文档起点到可视末尾，保证跨页代码块状态准确）
      let fence = ''
      const maxLine = editorView.visibleRanges.reduce(
        (acc, r) => Math.max(acc, doc.lineAt(r.to).number),
        1,
      )
      const visibleMin = editorView.visibleRanges.reduce(
        (acc, r) => Math.min(acc, doc.lineAt(r.from).number),
        maxLine,
      )

      for (let ln = 1; ln <= maxLine; ln += 1) {
        const line = doc.line(ln)
        const text = line.text
        const fenceMatch = FENCE_LINE_RE.exec(text)
        const wasInFence = Boolean(fence)
        let isFenceOpen = false
        let isFenceClose = false

        if (fenceMatch) {
          const marker = fenceMatch[1].slice(0, 3)
          if (!fence) {
            fence = marker
            isFenceOpen = true
          } else if (marker === fence) {
            fence = ''
            isFenceClose = true
          }
        }

        if (ln < visibleMin) continue
        if (ANCHOR_LINE_RE.test(text)) continue

        const isActive = active.has(ln)

        if (!text.trim()) {
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-blank' }) })
          continue
        }

        if (isFenceOpen) {
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-code-fence' }) })
          if (!isActive) {
            const lang = text.trim().slice(3).trim()
            items.push({
              from: line.from,
              to: line.to,
              deco: Decoration.replace({ widget: new CodeFenceWidget(lang, ln) }),
            })
          }
          continue
        }
        if (isFenceClose) {
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-code-fence-end' }) })
          continue
        }
        if (wasInFence) {
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-code' }) })
          continue
        }

        const headingMatch = /^(#{1,6})(\s+)(.+)$/.exec(text)
        if (headingMatch) {
          const level = headingMatch[1].length
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: `qm-cm-h${level}` }) })
          if (!isActive) {
            const prefixLen = headingMatch[1].length + headingMatch[2].length
            items.push({ from: line.from, to: line.from + prefixLen, deco: Decoration.replace({}) })
            decorateInline(line.from, text, items)
          }
          continue
        }

        const quoteMatch = /^(\s*>\s?)/.exec(text)
        if (quoteMatch) {
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-quote' }) })
          if (!isActive) {
            items.push({ from: line.from, to: line.from + quoteMatch[1].length, deco: Decoration.replace({}) })
            decorateInline(line.from, text, items)
          }
          continue
        }

        if (/^\s*(---|\*\*\*|___)\s*$/.test(text)) {
          if (!isActive) items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-hr' }) })
          continue
        }

        if (/^\s*\$\$.*\$\$\s*$/.test(text)) {
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-math' }) })
          continue
        }

        const taskMatch = /^(\s*[-*]\s+\[( |x|X)\]\s+)(.*)$/.exec(text)
        if (taskMatch) {
          if (!isActive) {
            const done = taskMatch[2].toLowerCase() === 'x'
            items.push({
              from: line.from,
              to: line.from + taskMatch[1].length,
              deco: Decoration.replace({ widget: new TaskCheckboxWidget(done, line.from) }),
            })
            if (done) {
              items.push({
                from: line.from + taskMatch[1].length,
                to: line.to,
                deco: Decoration.mark({ class: 'qm-cm-task-done' }),
              })
            }
            decorateInline(line.from, text, items)
          }
          continue
        }

        const bulletMatch = /^(\s*[-*]\s+)(.+)$/.exec(text)
        if (bulletMatch) {
          if (!isActive) {
            items.push({
              from: line.from,
              to: line.from + bulletMatch[1].length,
              deco: Decoration.replace({ widget: new BulletWidget() }),
            })
            decorateInline(line.from, text, items)
          }
          continue
        }

        if (!isActive) decorateInline(line.from, text, items)
      }

      // RangeSetBuilder 要求按 from 升序、同起点按 startSide 排列
      items.sort((a, b) => a.from - b.from || a.to - b.to)
      const builder = new RangeSetBuilder<Decoration>()
      for (const item of items) {
        if (item.from <= item.to) builder.add(item.from, item.to, item.deco)
      }
      return builder.finish()
    }
  },
  { decorations: (v) => v.decorations },
)

/** 按源码扫描标题行号（0-based），顺序与 props.headings 一致。 */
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

/** 渲染纯净阅读 HTML，并为代码块注入语言头与复制按钮。 */
function renderReadHtml(): void {
  if (props.mode !== 'read') return
  const source = (props.modelValue || '').replace(/^[ \t]*<!--\s*qmark-anchor:[^>]*-->[ \t]*$/gm, '')
  html.value = md.render(source)
  nextTick(() => {
    const root = previewRef.value
    if (!root) return
    const titles = root.querySelectorAll('h1, h2, h3, h4, h5, h6')
    props.headings.forEach((heading, index) => {
      const element = titles[index] as HTMLElement | undefined
      if (element) element.id = heading.anchor
    })
    // 为代码块包装头部栏与复制按钮
    root.querySelectorAll('pre').forEach((pre) => {
      if (pre.parentElement?.classList.contains('qm-code-card')) return
      const code = pre.querySelector('code')
      const langClass = [...(code?.classList ?? [])].find((c) => c.startsWith('language-'))
      const lang = langClass ? langClass.replace('language-', '') : 'code'
      const card = document.createElement('div')
      card.className = 'qm-code-card'
      const head = document.createElement('div')
      head.className = 'qm-code-head'
      const label = document.createElement('span')
      label.textContent = lang
      const copy = document.createElement('button')
      copy.type = 'button'
      copy.className = 'qm-code-copy'
      copy.textContent = '复制'
      copy.addEventListener('click', () => {
        navigator.clipboard?.writeText(code?.textContent ?? '').catch(() => undefined)
        copy.textContent = '已复制'
        window.setTimeout(() => {
          copy.textContent = '复制'
        }, 1400)
      })
      head.append(label, copy)
      pre.replaceWith(card)
      card.append(head, pre)
    })
  })
}

function gutterExtension(): Extension {
  return props.showLineNumbers ? lineNumbers() : []
}

function mountEditor(): void {
  const host = cmHostRef.value
  if (!host || view) return
  const state = EditorState.create({
    doc: props.modelValue || '',
    extensions: [
      history(),
      keymap.of([indentWithTab, ...defaultKeymap, ...historyKeymap]),
      markdownLang(),
      EditorView.lineWrapping,
      gutterComp.of(gutterExtension()),
      anchorComp.of(props.mode === 'live' ? anchorHidePlugin : []),
      liveComp.of(props.mode === 'live' ? livePreviewPlugin : []),
      EditorView.updateListener.of((update) => {
        if (!update.docChanged || syncingExternal) return
        emit('update:modelValue', update.state.doc.toString())
      }),
    ],
  })
  view = new EditorView({ state, parent: host })
}

function destroyEditor(): void {
  view?.destroy()
  view = null
}

/** 格式化微工具条插入片段。 */
function insertSnippet(kind: 'h2' | 'h3' | 'bold' | 'italic' | 'code' | 'codeblock' | 'quote' | 'task' | 'math'): void {
  if (!view) return
  const { from, to } = view.state.selection.main
  const selected = view.state.sliceDoc(from, to)
  const line = view.state.doc.lineAt(from)
  let insert = ''
  let anchorOffset = 0

  if (kind === 'h2') {
    insert = (line.text.trim() ? '\n' : '') + '## ' + (selected || '章节标题')
    anchorOffset = insert.length
  } else if (kind === 'h3') {
    insert = (line.text.trim() ? '\n' : '') + '### ' + (selected || '小节标题')
    anchorOffset = insert.length
  } else if (kind === 'bold') {
    insert = `**${selected || '重点'}**`
    anchorOffset = selected ? insert.length : 4
  } else if (kind === 'italic') {
    insert = `*${selected || '斜体'}*`
    anchorOffset = selected ? insert.length : 3
  } else if (kind === 'code') {
    insert = `\`${selected || 'code'}\``
    anchorOffset = selected ? insert.length : 5
  } else if (kind === 'codeblock') {
    insert = `${line.text.trim() ? '\n' : ''}\`\`\`\n${selected || ''}\n\`\`\``
    anchorOffset = insert.indexOf('\n```')
  } else if (kind === 'quote') {
    insert = `${line.text.trim() ? '\n' : ''}> ${selected || '引用内容'}`
    anchorOffset = insert.length
  } else if (kind === 'task') {
    insert = `${line.text.trim() ? '\n' : ''}- [ ] ${selected || '待办事项'}`
    anchorOffset = insert.length
  } else if (kind === 'math') {
    insert = `${line.text.trim() ? '\n' : ''}$$${selected || 'E = mc^2'}$$`
    anchorOffset = insert.length - 2
  }

  view.dispatch({
    changes: { from, to, insert },
    selection: { anchor: from + anchorOffset },
  })
  view.focus()
}

function scrollToAnchor(anchor: string): void {
  if (props.mode === 'read') {
    const root = previewRef.value
    const element = document.getElementById(anchor)
    if (root && element && root.contains(element)) {
      element.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
    return
  }
  if (!view) return
  const docText = view.state.doc.toString()
  const lines = headingLines(docText)
  const index = sourceHeadingIndex(anchor, docText, lines)
  if (index < 0) return
  const lineNumber = lines[index] + 1
  if (lineNumber > view.state.doc.lines) return
  const pos = view.state.doc.line(lineNumber).from
  view.dispatch({ effects: EditorView.scrollIntoView(pos, { y: 'start', yMargin: 84 }) })
}

function measureVisibleAnchor(): void {
  if (props.mode !== 'read') return
  const root = previewRef.value
  if (!root) return
  const titles = [...root.querySelectorAll<HTMLElement>('h2, h3, h4, h5, h6')].filter((el) => el.id)
  if (!titles.length) return
  const line = 96
  let current: string | null = null
  titles.forEach((el) => {
    if (el.getBoundingClientRect().top <= line) current = el.id
  })
  const anchor = current || titles[0].id
  if (anchor === lastAnchor) return
  lastAnchor = anchor
  emit('visible-anchor', anchor)
}

function onPreviewClick(event: MouseEvent): void {
  const target = event.target as HTMLElement | null
  const link = target?.closest('a[href]')
  if (!link) return
  const href = link.getAttribute('href') || ''
  if (href.startsWith('#')) {
    event.preventDefault()
    emit('navigate', decodeURIComponent(href.slice(1)))
  }
}

function onStageScroll(): void {
  if (scrollFrame) return
  scrollFrame = requestAnimationFrame(() => {
    scrollFrame = 0
    measureVisibleAnchor()
  })
}

watch(
  () => props.modelValue,
  (next) => {
    if (props.mode === 'read') {
      renderReadHtml()
      return
    }
    if (!view) return
    const current = view.state.doc.toString()
    if (next === current) return
    syncingExternal = true
    view.dispatch({ changes: { from: 0, to: current.length, insert: next || '' } })
    syncingExternal = false
  },
)

watch(
  () => props.headings,
  () => {
    if (props.mode === 'read') renderReadHtml()
  },
  { deep: true },
)

watch(
  () => props.mode,
  async (next) => {
    if (next === 'read') {
      destroyEditor()
      renderReadHtml()
      lastAnchor = null
      await nextTick()
      measureVisibleAnchor()
      return
    }
    await nextTick()
    if (!view) {
      mountEditor()
    } else {
      view.dispatch({
        effects: [
          anchorComp.reconfigure(next === 'live' ? anchorHidePlugin : []),
          liveComp.reconfigure(next === 'live' ? livePreviewPlugin : []),
        ],
      })
    }
  },
)

watch(
  () => props.showLineNumbers,
  () => {
    if (!view) return
    view.dispatch({ effects: gutterComp.reconfigure(gutterExtension()) })
  },
)

watch(
  () => props.focus?.token,
  async () => {
    if (!props.focus) return
    await nextTick()
    scrollToAnchor(props.focus.anchor)
  },
)

onMounted(() => {
  if (isEditing.value) mountEditor()
  else renderReadHtml()
  // 监听外层滚动画布以在纯净阅读时同步高亮大纲
  cmHostRef.value?.closest('.qm-stage')?.addEventListener('scroll', onStageScroll, { passive: true })
  previewRef.value?.closest('.qm-stage')?.addEventListener('scroll', onStageScroll, { passive: true })
})

onBeforeUnmount(() => {
  if (scrollFrame) cancelAnimationFrame(scrollFrame)
  destroyEditor()
})
</script>

<template>
  <div class="qm-doc-editor" :class="{ 'no-lines': !props.showLineNumbers }">
    <div v-if="isEditing" class="qm-format-bar" role="toolbar" aria-label="Markdown 格式工具">
      <button type="button" class="qm-fmt-btn" title="二级标题" @click="insertSnippet('h2')">H2</button>
      <button type="button" class="qm-fmt-btn" title="三级标题" @click="insertSnippet('h3')">H3</button>
      <button type="button" class="qm-fmt-btn" title="加粗" @click="insertSnippet('bold')">B</button>
      <button type="button" class="qm-fmt-btn" title="斜体" @click="insertSnippet('italic')">I</button>
      <button type="button" class="qm-fmt-btn" title="行内代码" @click="insertSnippet('code')">`</button>
      <button type="button" class="qm-fmt-btn" title="代码块" @click="insertSnippet('codeblock')">{ }</button>
      <span class="qm-fmt-sep" aria-hidden="true"></span>
      <button type="button" class="qm-fmt-btn" title="引用块" @click="insertSnippet('quote')">&gt;</button>
      <button type="button" class="qm-fmt-btn" title="任务项" @click="insertSnippet('task')">[ ]</button>
      <button type="button" class="qm-fmt-btn" title="公式块" @click="insertSnippet('math')">∑</button>
      <span class="qm-fmt-tip">⌘E 切模式 · ⌘\ 专注 · ⌘S 保存</span>
    </div>

    <div v-if="isEditing" ref="cmHostRef" class="qm-cm-host" aria-label="Markdown 连续直编区"></div>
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
