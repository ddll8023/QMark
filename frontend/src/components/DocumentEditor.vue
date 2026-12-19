<!-- 中栏正文：基于 CodeMirror 6 的实时预览（连续直编）与纯源码编辑器，外加 markdown-it 纯净阅读视图；支持行号与空行标记、格式化微工具条、大纲双向定位与锚点注释原子隐藏。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Compartment, EditorState, RangeSetBuilder, StateField } from '@codemirror/state'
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
import katex from 'katex'
import { createMarkdown, isSvgFence, renderCodeCard, renderMarkdown, renderSvgFigure } from '../utils/markdown'
import type { Heading } from '../api/types'
import QmTooltip from './QmTooltip.vue'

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
/** 已注册 scroll 监听的外层画布节点：画布不属于本组件，卸载时逐个移除。 */
let scrollStages: Element[] = []
let lastAnchor: string | null = null

const gutterComp = new Compartment()
const liveComp = new Compartment()
const anchorComp = new Compartment()

const ANCHOR_LINE_RE = /^[ \t]*<!--\s*qmark-anchor:[^>]*-->[ \t]*$/
const HEADING_LINE_RE = /^(#{1,6})\s+\S/
const FENCE_LINE_RE = /^\s*(```+|~~~+)/

/** 围栏闭合判定：同字符、长度不少于开围栏且其后只有空白（与 markdown-it 口径一致）。 */
function isFenceClose(line: string, open: string): boolean {
  const marker = FENCE_LINE_RE.exec(line)?.[1]
  if (!marker) return false
  return marker[0] === open[0] && marker.length >= open.length && line.trim().length === marker.length
}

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

/** 构造代码块卡片：结构与纯 Markdown 渲染同源，复制由全局委托处理。 */
function buildCodeCard(lang: string, codeText: string): HTMLElement {
  const host = document.createElement('div')
  host.innerHTML = renderCodeCard(lang, codeText)
  return host.firstElementChild as HTMLElement
}

/** 点击非聚焦预览块时将光标移入源码起始位置以展开编辑。 */
function bindClickToEdit(el: HTMLElement, editorView: EditorView, pos: number): void {
  el.addEventListener('mousedown', (event) => {
    const target = event.target as HTMLElement | null
    if (target?.closest('button, a')) return
    event.preventDefault()
    const safePos = Math.min(pos, editorView.state.doc.length)
    editorView.dispatch({ selection: { anchor: safePos } })
    editorView.focus()
  })
}

/** 小部件：块级 Markdown 预览（公式块、表格、SVG、引用、分割线等）。 */
class BlockPreviewWidget extends WidgetType {
  constructor(
    readonly key: string,
    readonly html: string,
    readonly pos: number,
    readonly extraClass = '',
  ) {
    super()
  }

  override eq(other: BlockPreviewWidget): boolean {
    return other.key === this.key && other.html === this.html && other.pos === this.pos
  }

  toDOM(editorView: EditorView): HTMLElement {
    const wrap = document.createElement('div')
    wrap.className = `qm-cm-block-widget${this.extraClass ? ` ${this.extraClass}` : ''}`
    wrap.innerHTML = this.html
    bindClickToEdit(wrap, editorView, this.pos)
    return wrap
  }

  override ignoreEvent(): boolean {
    return true
  }
}

/** 小部件：围栏代码块预览（与纯净阅读 .qm-code-card 一致）。 */
class CodeBlockPreviewWidget extends WidgetType {
  constructor(
    readonly lang: string,
    readonly code: string,
    readonly pos: number,
  ) {
    super()
  }

  override eq(other: CodeBlockPreviewWidget): boolean {
    return other.lang === this.lang && other.code === this.code && other.pos === this.pos
  }

  toDOM(editorView: EditorView): HTMLElement {
    const wrap = document.createElement('div')
    wrap.className = 'qm-cm-block-widget qm-cm-block-code'
    wrap.appendChild(buildCodeCard(this.lang, this.code))
    bindClickToEdit(wrap, editorView, this.pos)
    return wrap
  }

  override ignoreEvent(): boolean {
    return true
  }
}

/** 小部件：独立图片行预览，加载失败时显示地址提示以便排查或点击编辑。 */
class ImageBlockWidget extends WidgetType {
  constructor(
    readonly src: string,
    readonly alt: string,
    readonly title: string,
    readonly pos: number,
  ) {
    super()
  }

  override eq(other: ImageBlockWidget): boolean {
    return (
      other.src === this.src &&
      other.alt === this.alt &&
      other.title === this.title &&
      other.pos === this.pos
    )
  }

  toDOM(editorView: EditorView): HTMLElement {
    const wrap = document.createElement('div')
    wrap.className = 'qm-cm-block-widget qm-cm-img-block'
    const img = document.createElement('img')
    img.src = this.src
    img.alt = this.alt
    if (this.title) img.title = this.title
    img.loading = 'lazy'
    img.addEventListener('error', () => {
      img.style.display = 'none'
      if (!wrap.querySelector('.qm-cm-img-fallback')) {
        const tip = document.createElement('div')
        tip.className = 'qm-cm-img-fallback'
        tip.textContent = `图片加载失败：${this.alt || this.src}`
        wrap.appendChild(tip)
      }
    })
    wrap.appendChild(img)
    bindClickToEdit(wrap, editorView, this.pos)
    return wrap
  }

  override ignoreEvent(): boolean {
    return true
  }
}

/** 小部件：行内图片缩略图。 */
class InlineImageWidget extends WidgetType {
  constructor(
    readonly src: string,
    readonly alt: string,
  ) {
    super()
  }

  override eq(other: InlineImageWidget): boolean {
    return other.src === this.src && other.alt === this.alt
  }

  toDOM(): HTMLElement {
    const img = document.createElement('img')
    img.className = 'qm-cm-inline-img'
    img.src = this.src
    img.alt = this.alt
    img.loading = 'lazy'
    return img
  }
}

/** 小部件：行内 KaTeX 公式。 */
class InlineMathWidget extends WidgetType {
  constructor(readonly formula: string) {
    super()
  }

  override eq(other: InlineMathWidget): boolean {
    return other.formula === this.formula
  }

  toDOM(): HTMLElement {
    const span = document.createElement('span')
    span.className = 'qm-cm-inline-math'
    span.innerHTML = katex.renderToString(this.formula, { displayMode: false, throwOnError: false })
    return span
  }
}

/** 小部件：行内安全 SVG。 */
class InlineHtmlWidget extends WidgetType {
  constructor(readonly html: string) {
    super()
  }

  override eq(other: InlineHtmlWidget): boolean {
    return other.html === this.html
  }

  toDOM(): HTMLElement {
    const span = document.createElement('span')
    span.innerHTML = this.html
    return span
  }
}

const IMAGE_LINE_RE = /^\s*!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)\s*$/
const MATH_SINGLE_RE = /^\s*\$\$(.+)\$\$\s*$/
const MATH_FENCE_RE = /^\s*\$\$\s*$/
const TABLE_SEP_RE = /^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*(?::?-{3,}:?\s*)?\|?\s*$/
const HR_LINE_RE = /^\s*(?:-\s*){3,}$|^\s*(?:\*\s*){3,}$|^\s*(?:_\s*){3,}$/
const SVG_START_RE = /^\s*<svg(?:\s|>|\/|$)/i
const SVG_END_RE = /<\/svg>/i

function hasSelectionOverlap(state: EditorState, from: number, to: number): boolean {
  for (const range of state.selection.ranges) {
    if (range.from <= to && range.to >= from) return true
  }
  return false
}

/** 构建块级实时预览装饰（StateField 才能提供跨行 block replace）。 */
function buildBlockDecorations(state: EditorState): DecorationSet {
  const builder = new RangeSetBuilder<Decoration>()
  const doc = state.doc
  let ln = 1

  while (ln <= doc.lines) {
    const line = doc.line(ln)
    const text = line.text

    if (ANCHOR_LINE_RE.test(text) || !text.trim()) {
      ln += 1
      continue
    }

    // 1. 围栏代码块（仅闭合块替换，避免未闭合输入时误折叠后续内容）
    const fenceMatch = FENCE_LINE_RE.exec(text)
    if (fenceMatch) {
      const fenceMarker = fenceMatch[1]
      const lang = text.slice(text.indexOf(fenceMarker) + fenceMarker.length).trim()
      let closeLn = -1
      for (let k = ln + 1; k <= doc.lines; k += 1) {
        if (isFenceClose(doc.line(k).text, fenceMarker)) {
          closeLn = k
          break
        }
      }
      if (closeLn > 0) {
        const endLine = doc.line(closeLn)
        if (!hasSelectionOverlap(state, line.from, endLine.to)) {
          const codeLines: string[] = []
          for (let k = ln + 1; k < closeLn; k += 1) codeLines.push(doc.line(k).text)
          const code = codeLines.join('\n')
          // SVG 围栏直接出图形，与纯 Markdown 渲染同容器；其余围栏仍是代码卡片
          const figure = isSvgFence(code) ? renderSvgFigure(code) : null
          builder.add(
            line.from,
            endLine.to,
            Decoration.replace({
              block: true,
              widget: figure
                ? new BlockPreviewWidget('svg', figure, line.from)
                : new CodeBlockPreviewWidget(lang, code, line.from),
            }),
          )
        }
        ln = closeLn + 1
        continue
      }
    }

    // 2. 单行 / 多行块级公式 $$...$$
    const singleMath = MATH_SINGLE_RE.exec(text)
    if (singleMath) {
      if (!hasSelectionOverlap(state, line.from, line.to)) {
        const rendered = katex.renderToString(singleMath[1].trim(), {
          displayMode: true,
          throwOnError: false,
        })
        builder.add(
          line.from,
          line.to,
          Decoration.replace({
            block: true,
            widget: new BlockPreviewWidget('math', `<div class="katex-display">${rendered}</div>`, line.from),
          }),
        )
      }
      ln += 1
      continue
    }

    if (MATH_FENCE_RE.test(text)) {
      let closeLn = -1
      for (let k = ln + 1; k <= doc.lines; k += 1) {
        if (MATH_FENCE_RE.test(doc.line(k).text)) {
          closeLn = k
          break
        }
      }
      if (closeLn > 0) {
        const endLine = doc.line(closeLn)
        if (!hasSelectionOverlap(state, line.from, endLine.to)) {
          const buf: string[] = []
          for (let k = ln + 1; k < closeLn; k += 1) buf.push(doc.line(k).text)
          const rendered = katex.renderToString(buf.join('\n').trim(), {
            displayMode: true,
            throwOnError: false,
          })
          builder.add(
            line.from,
            endLine.to,
            Decoration.replace({
              block: true,
              widget: new BlockPreviewWidget('math', `<div class="katex-display">${rendered}</div>`, line.from),
            }),
          )
        }
        ln = closeLn + 1
        continue
      }
    }

    // 3. 安全 SVG 块
    if (SVG_START_RE.test(text)) {
      let closeLn = SVG_END_RE.test(text) ? ln : -1
      if (closeLn < 0) {
        for (let k = ln + 1; k <= doc.lines; k += 1) {
          if (SVG_END_RE.test(doc.line(k).text)) {
            closeLn = k
            break
          }
        }
      }
      if (closeLn > 0) {
        const endLine = doc.line(closeLn)
        if (!hasSelectionOverlap(state, line.from, endLine.to)) {
          const raw = doc.sliceString(line.from, endLine.to)
          const rendered = renderMarkdown(raw)
          if (rendered.includes('qm-svg-wrap')) {
            builder.add(
              line.from,
              endLine.to,
              Decoration.replace({
                block: true,
                widget: new BlockPreviewWidget('svg', rendered, line.from),
              }),
            )
          }
        }
        ln = closeLn + 1
        continue
      }
    }

    // 4. GFM 表格块
    if (text.includes('|') && ln + 1 <= doc.lines && TABLE_SEP_RE.test(doc.line(ln + 1).text)) {
      let endLn = ln + 1
      while (endLn + 1 <= doc.lines) {
        const nextText = doc.line(endLn + 1).text
        if (!nextText.trim() || !nextText.includes('|') || ANCHOR_LINE_RE.test(nextText)) break
        endLn += 1
      }
      const endLine = doc.line(endLn)
      if (!hasSelectionOverlap(state, line.from, endLine.to)) {
        const rendered = renderMarkdown(doc.sliceString(line.from, endLine.to))
        builder.add(
          line.from,
          endLine.to,
          Decoration.replace({
            block: true,
            widget: new BlockPreviewWidget('table', rendered, line.from),
          }),
        )
      }
      ln = endLn + 1
      continue
    }

    // 5. 独立图片行
    const imgMatch = IMAGE_LINE_RE.exec(text)
    if (imgMatch) {
      if (!hasSelectionOverlap(state, line.from, line.to)) {
        builder.add(
          line.from,
          line.to,
          Decoration.replace({
            block: true,
            widget: new ImageBlockWidget(imgMatch[2], imgMatch[1], imgMatch[3] || '', line.from),
          }),
        )
      }
      ln += 1
      continue
    }

    // 6. 分割线（排除紧邻普通段落的 setext 二级标题）
    if (HR_LINE_RE.test(text)) {
      const prevText = ln > 1 ? doc.line(ln - 1).text.trim() : ''
      const isSetext =
        Boolean(prevText) &&
        !ANCHOR_LINE_RE.test(prevText) &&
        !HEADING_LINE_RE.test(prevText) &&
        !HR_LINE_RE.test(prevText)
      if (!isSetext && !hasSelectionOverlap(state, line.from, line.to)) {
        builder.add(
          line.from,
          line.to,
          Decoration.replace({
            block: true,
            widget: new BlockPreviewWidget('hr', '<hr />', line.from, 'qm-cm-block-hr'),
          }),
        )
      }
      ln += 1
      continue
    }

    // 7. 连续引用块
    if (/^\s*>\s?/.test(text)) {
      let endLn = ln
      while (endLn + 1 <= doc.lines) {
        const nextText = doc.line(endLn + 1).text
        if (!/^\s*>\s?/.test(nextText)) break
        endLn += 1
      }
      const endLine = doc.line(endLn)
      if (!hasSelectionOverlap(state, line.from, endLine.to)) {
        const rendered = renderMarkdown(doc.sliceString(line.from, endLine.to))
        builder.add(
          line.from,
          endLine.to,
          Decoration.replace({
            block: true,
            widget: new BlockPreviewWidget('quote', rendered, line.from),
          }),
        )
      }
      ln = endLn + 1
      continue
    }

    ln += 1
  }

  return builder.finish()
}

/** 块级实时预览 StateField。 */
const liveBlockField = StateField.define<DecorationSet>({
  create(state) {
    return buildBlockDecorations(state)
  },
  update(decorations, tr) {
    if (tr.docChanged || tr.selection) {
      return buildBlockDecorations(tr.state)
    }
    return decorations
  },
  provide: (field) => EditorView.decorations.from(field),
})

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

/** 对非激活行的行内 Markdown 语法应用实时预览装饰，按优先级跳过已占用区间避免嵌套冲突。 */
function decorateInline(
  lineFrom: number,
  text: string,
  items: { from: number; to: number; deco: Decoration }[],
): void {
  const ranges: Array<[number, number]> = []
  const isFree = (start: number, end: number) =>
    ranges.every(([s, e]) => end <= s || start >= e)
  const claim = (start: number, end: number) => {
    ranges.push([start, end])
  }

  const pushWrapped = (start: number, end: number, openLen: number, closeLen: number, cls: string) => {
    items.push({ from: lineFrom + start, to: lineFrom + start + openLen, deco: Decoration.replace({}) })
    items.push({
      from: lineFrom + start + openLen,
      to: lineFrom + end - closeLen,
      deco: Decoration.mark({ class: cls }),
    })
    items.push({ from: lineFrom + end - closeLen, to: lineFrom + end, deco: Decoration.replace({}) })
  }

  // 1. 行内代码
  for (const m of text.matchAll(/`([^`\n]+)`/g)) {
    if (m.index === undefined) continue
    const s = m.index
    const e = s + m[0].length
    if (!isFree(s, e)) continue
    claim(s, e)
    pushWrapped(s, e, 1, 1, 'qm-cm-inline-code')
  }

  // 2. 行内图片 ![alt](url)
  for (const m of text.matchAll(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)/g)) {
    if (m.index === undefined) continue
    const s = m.index
    const e = s + m[0].length
    if (!isFree(s, e)) continue
    claim(s, e)
    items.push({
      from: lineFrom + s,
      to: lineFrom + e,
      deco: Decoration.replace({ widget: new InlineImageWidget(m[2], m[1]) }),
    })
  }

  // 3. 行内 SVG
  for (const m of text.matchAll(/<svg\b[^>]*>[\s\S]*?<\/svg>/gi)) {
    if (m.index === undefined) continue
    const s = m.index
    const e = s + m[0].length
    if (!isFree(s, e)) continue
    const rendered = renderMarkdown(m[0])
    if (!rendered.includes('qm-svg-wrap')) continue
    claim(s, e)
    items.push({
      from: lineFrom + s,
      to: lineFrom + e,
      deco: Decoration.replace({ widget: new InlineHtmlWidget(rendered) }),
    })
  }

  // 4. 行内公式 $...$
  for (const m of text.matchAll(/(?<!\$)\$(?!\s)([^$\n]+?)(?<!\s)\$(?!\$)/g)) {
    if (m.index === undefined) continue
    const s = m.index
    const e = s + m[0].length
    if (!isFree(s, e)) continue
    claim(s, e)
    items.push({
      from: lineFrom + s,
      to: lineFrom + e,
      deco: Decoration.replace({ widget: new InlineMathWidget(m[1]) }),
    })
  }

  // 5. 链接 [text](url)，显式排除前置 ! 避免误伤图片
  for (const m of text.matchAll(/(?<!!)\[([^\]]+)\]\(([^)\s]+)\)/g)) {
    if (m.index === undefined) continue
    const s = m.index
    const e = s + m[0].length
    if (!isFree(s, e)) continue
    claim(s, e)
    const labelLen = m[1].length
    items.push({ from: lineFrom + s, to: lineFrom + s + 1, deco: Decoration.replace({}) })
    items.push({
      from: lineFrom + s + 1,
      to: lineFrom + s + 1 + labelLen,
      deco: Decoration.mark({ class: 'qm-cm-link' }),
    })
    items.push({ from: lineFrom + s + 1 + labelLen, to: lineFrom + e, deco: Decoration.replace({}) })
  }

  // 6. 删除线 ~~text~~
  for (const m of text.matchAll(/~~([^~\n]+)~~/g)) {
    if (m.index === undefined) continue
    const s = m.index
    const e = s + m[0].length
    if (!isFree(s, e)) continue
    claim(s, e)
    pushWrapped(s, e, 2, 2, 'qm-cm-strike')
  }

  // 7. 加粗 **text**
  for (const m of text.matchAll(/\*\*([^*\n]+)\*\*/g)) {
    if (m.index === undefined) continue
    const s = m.index
    const e = s + m[0].length
    if (!isFree(s, e)) continue
    claim(s, e)
    pushWrapped(s, e, 2, 2, 'qm-cm-strong')
  }

  // 8. 斜体 *text*
  for (const m of text.matchAll(/(?<!\*)\*([^*\n]+)\*(?!\*)/g)) {
    if (m.index === undefined) continue
    const s = m.index
    const e = s + m[0].length
    if (!isFree(s, e)) continue
    claim(s, e)
    pushWrapped(s, e, 1, 1, 'qm-cm-em')
  }
}

/** 实时预览装饰插件：处理单行与行内语法（跨行块级元素由 liveBlockField 接管）。 */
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

      let fence = ''
      let inMathBlock = false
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
        let isFenceLine = false

        if (fenceMatch) {
          const marker = fenceMatch[1]
          if (!fence) {
            fence = marker
            isFenceLine = true
          } else if (isFenceClose(text, fence)) {
            fence = ''
            isFenceLine = true
          }
        }

        const wasInMath = inMathBlock
        let isMathFence = false
        if (!wasInFence && !isFenceLine && MATH_FENCE_RE.test(text)) {
          inMathBlock = !inMathBlock
          isMathFence = true
        }

        if (ln < visibleMin) continue
        if (ANCHOR_LINE_RE.test(text)) continue

        const isActive = active.has(ln)

        if (!text.trim()) {
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-blank' }) })
          continue
        }

        // 聚焦展开源码时的代码块与公式块内部行仅保留源码样式，不解析行内 Markdown
        if (isFenceLine || wasInFence) {
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-code' }) })
          continue
        }
        if (isMathFence || wasInMath) {
          items.push({ from: line.from, to: line.from, deco: Decoration.line({ class: 'qm-cm-math-source' }) })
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

        const olMatch = /^(\s*)(\d+\.\s+)(.+)$/.exec(text)
        if (olMatch) {
          if (!isActive) {
            const numStart = line.from + olMatch[1].length
            items.push({
              from: numStart,
              to: numStart + olMatch[2].length,
              deco: Decoration.mark({ class: 'qm-cm-ol-num' }),
            })
            decorateInline(line.from, text, items)
          }
          continue
        }

        if (!isActive) decorateInline(line.from, text, items)
      }

      // RangeSetBuilder 要求按 from 升序、同起点按 to 升序排列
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
      const marker = fenceMatch[1]
      if (!fence) fence = marker
      else if (isFenceClose(line, fence)) fence = ''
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

/** 渲染纯净阅读 HTML；代码卡片与表格容器已由 Markdown 渲染器产出，这里只补大纲锚点。 */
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
      liveComp.of(props.mode === 'live' ? [liveBlockField, livePreviewPlugin] : []),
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
          liveComp.reconfigure(next === 'live' ? [liveBlockField, livePreviewPlugin] : []),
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
  // 监听外层滚动画布以在纯净阅读时同步高亮大纲；画布常驻，卸载时必须逐一摘掉监听
  const stages = new Set<Element>()
  const hostStage = cmHostRef.value?.closest('.qm-stage')
  const previewStage = previewRef.value?.closest('.qm-stage')
  if (hostStage) stages.add(hostStage)
  if (previewStage) stages.add(previewStage)
  scrollStages = [...stages]
  for (const stage of scrollStages) stage.addEventListener('scroll', onStageScroll, { passive: true })
})

onBeforeUnmount(() => {
  for (const stage of scrollStages) stage.removeEventListener('scroll', onStageScroll)
  scrollStages = []
  if (scrollFrame) cancelAnimationFrame(scrollFrame)
  destroyEditor()
})
</script>

<template>
  <div class="qm-doc-editor" :class="{ 'no-lines': !props.showLineNumbers }">
    <div v-if="isEditing" class="qm-format-bar" role="toolbar" aria-label="Markdown 格式工具">
      <QmTooltip text="二级标题"><button type="button" class="qm-fmt-btn" aria-label="二级标题" @click="insertSnippet('h2')">H2</button></QmTooltip>
      <QmTooltip text="三级标题"><button type="button" class="qm-fmt-btn" aria-label="三级标题" @click="insertSnippet('h3')">H3</button></QmTooltip>
      <QmTooltip text="加粗"><button type="button" class="qm-fmt-btn" aria-label="加粗" @click="insertSnippet('bold')">B</button></QmTooltip>
      <QmTooltip text="斜体"><button type="button" class="qm-fmt-btn" aria-label="斜体" @click="insertSnippet('italic')">I</button></QmTooltip>
      <QmTooltip text="行内代码"><button type="button" class="qm-fmt-btn" aria-label="行内代码" @click="insertSnippet('code')">`</button></QmTooltip>
      <QmTooltip text="代码块"><button type="button" class="qm-fmt-btn" aria-label="代码块" @click="insertSnippet('codeblock')">{ }</button></QmTooltip>
      <span class="qm-fmt-sep" aria-hidden="true"></span>
      <QmTooltip text="引用块"><button type="button" class="qm-fmt-btn" aria-label="引用块" @click="insertSnippet('quote')">&gt;</button></QmTooltip>
      <QmTooltip text="任务项"><button type="button" class="qm-fmt-btn" aria-label="任务项" @click="insertSnippet('task')">[ ]</button></QmTooltip>
      <QmTooltip text="公式块"><button type="button" class="qm-fmt-btn" aria-label="公式块" @click="insertSnippet('math')">∑</button></QmTooltip>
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
