/** Markdown 渲染配置：正文与题目（题干 / 选项 / 答案 / 解析）必须共用同一套 GFM + LaTeX + 安全 SVG 规则，
 *  围栏代码块（SVG 直接成图，其余为卡片 + 行号 + 着色）与表格容器也由这里统一产出，避免两处观感分叉；
 *  列表纯文本摘要（plainExcerpt）与 SVG 围栏扫描/归一化同样由此导出。 */
import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import 'markdown-it-texmath/css/texmath.css'
import { highlightCode, normalizeLang } from './highlight'

const SAFE_SVG_DATA_RE = /^data:image\/svg\+xml[;,]/i
const SVG_OPEN_RE = /^<svg(?:\s|>|\/|$)/i
const SVG_CLOSE_RE = /<\/svg>/i
const SVG_INLINE_RE = /^<svg\b[^>]*>[\s\S]*?<\/svg>/i
const DANGEROUS_URI_RE = /^\s*(?:javascript:|data:text\/html)/i

/** 围栏内容判定：整段就是一个 `<svg>…</svg>` 时按图形渲染，不依赖围栏语言名。 */
export function isSvgFence(code: string): boolean {
  const text = code.trim()
  return /^<svg(?:\s|>|\/|$)/i.test(text) && /<\/svg>$/i.test(text)
}

/** 清洗内联 SVG：剔除脚本、外部对象、事件属性与危险链接，其余 HTML 仍由 html:false 拦截。 */
function sanitizeSvg(raw: string): string | null {
  if (typeof DOMParser === 'undefined') return null
  const doc = new DOMParser().parseFromString(raw.trim(), 'image/svg+xml')
  if (doc.querySelector('parsererror')) return null
  const root = doc.documentElement
  if (!root || root.tagName.toLowerCase() !== 'svg') return null

  const all = [root, ...root.querySelectorAll('*')]
  for (const el of all) {
    // XML 解析标签名大小写敏感，querySelectorAll('script, foreignObject') 会漏掉全小写变体，按 localName 统一判定
    const tag = el.localName.toLowerCase()
    if (tag === 'script' || tag === 'foreignobject') {
      el.remove()
      continue
    }
    for (const attr of [...el.attributes]) {
      const name = attr.name.toLowerCase()
      if (name.startsWith('on')) {
        el.removeAttribute(attr.name)
      } else if ((name === 'href' || name === 'xlink:href') && DANGEROUS_URI_RE.test(attr.value)) {
        el.removeAttribute(attr.name)
      }
    }
  }
  return new XMLSerializer().serializeToString(root)
}

function registerSafeSvg(markdown: MarkdownIt): void {
  const baseValidate = markdown.validateLink.bind(markdown)
  markdown.validateLink = (url: string) => baseValidate(url) || SAFE_SVG_DATA_RE.test(url.trim())

  markdown.block.ruler.before('html_block', 'svg_block', (state, startLine, endLine, silent) => {
    const start = state.bMarks[startLine] + state.tShift[startLine]
    const firstLine = state.src.slice(start, state.eMarks[startLine])
    if (!SVG_OPEN_RE.test(firstLine)) return false

    let nextLine = startLine
    let foundClose = SVG_CLOSE_RE.test(firstLine)
    while (!foundClose && nextLine + 1 < endLine) {
      nextLine += 1
      const lineText = state.src.slice(state.bMarks[nextLine], state.eMarks[nextLine])
      if (SVG_CLOSE_RE.test(lineText)) foundClose = true
    }
    if (!foundClose) return false

    const raw = state.getLines(startLine, nextLine + 1, state.blkIndent, false)
    const figure = renderSvgFigure(raw)
    if (!figure) return false
    if (silent) return true

    const token = state.push('html_block', '', 0)
    token.map = [startLine, nextLine + 1]
    token.content = `${figure}\n`
    state.line = nextLine + 1
    return true
  })

  markdown.inline.ruler.before('html_inline', 'svg_inline', (state, silent) => {
    const tail = state.src.slice(state.pos)
    if (!SVG_OPEN_RE.test(tail)) return false
    const match = SVG_INLINE_RE.exec(tail)
    if (!match) return false

    const clean = sanitizeSvg(match[0])
    if (!clean) return false
    if (!silent) {
      const token = state.push('html_inline', '', 0)
      token.content = `<span class="qm-svg-wrap is-inline">${clean}</span>`
    }
    state.pos += match[0].length
    return true
  })
}

/** 图形的唯一产出：清洗后的内联 SVG 包进滚动容器；清洗或解析失败返回 null 由调用方回退。 */
export function renderSvgFigure(raw: string): string | null {
  const clean = sanitizeSvg(raw)
  return clean ? `<div class="qm-svg-wrap">${clean}</div>` : null
}

/** 转义到属性值：语言名来自围栏标记，属不可信输入。 */
function escapeAttr(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

/**
 * 代码卡片结构：正文、实时预览、题目（题干 / 选项 / 答案 / 解析）共用同一份，
 * 复制按钮由 main.ts 的全局委托接管，渲染层不再逐处绑事件。
 */
export function renderCodeCard(lang: string, code: string): string {
  const language = normalizeLang(lang)
  const label = language === 'text' ? 'code' : language
  return (
    `<div class="qm-code-card" data-lang="${escapeAttr(label)}">` +
    '<div class="qm-code-head">' +
    `<span class="qm-code-lang"><i class="qm-code-dot"></i>${escapeAttr(label)}</span>` +
    '<button class="qm-code-copy" type="button">复制</button>' +
    '</div>' +
    `<pre class="qm-pre"><code class="language-${escapeAttr(language)}">${highlightCode(code, language)}</code></pre>` +
    '</div>'
  )
}

/** 创建渲染器：代码卡片、SVG 围栏图形与表格容器在规则层产出，正文与题目共用同一份配置，调用方不再追加渲染规则。 */
export function createMarkdown(): MarkdownIt {
  const markdown = new MarkdownIt({ html: false, linkify: true })
  markdown.use(texmath, {
    engine: katex,
    delimiters: 'dollars',
    katexOptions: { trust: false, throwOnError: false },
  })
  // 围栏代码块：内容整段是 SVG 时直接出图形（与裸内联 SVG 同容器），其余产出代码卡片。
  markdown.renderer.rules.fence = (tokens, idx) => {
    const token = tokens[idx]
    const code = token.content.replace(/\n$/, '')
    if (isSvgFence(code)) {
      const figure = renderSvgFigure(code)
      if (figure) return `${figure}\n`
    }
    const info = token.info.trim().split(/\s+/)[0] ?? ''
    return `${renderCodeCard(info, code)}\n`
  }
  // 表格包一层容器：圆角与横向滚动交给容器，表头底色和斑马纹才不会被滚动裁断。
  markdown.renderer.rules.table_open = () => '<div class="qm-table-wrap"><table>\n'
  markdown.renderer.rules.table_close = () => '</table></div>\n'
  registerSafeSvg(markdown)
  return markdown
}

/** 题目与正文共用的渲染实例：代码卡片、表格容器都由此产出，不再有第二套结构。 */
const renderer = createMarkdown()

/** 渲染一段 Markdown 片段，空输入返回空串。 */
export function renderMarkdown(source: string): string {
  return source ? renderer.render(source) : ''
}

const FENCE_OPEN_RE = /^\s*(`{3,}|~{3,})/
const TABLE_SEP_LINE_RE = /^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$/

interface FenceRange {
  /** 开围栏行号（0 起）。 */
  start: number
  /** 闭围栏行号；未闭合时等于总行数。 */
  end: number
  body: string
}

/** 按行遍历围栏代码块；未闭合的围栏延续到文末。 */
function* fenceRanges(source: string): Generator<FenceRange> {
  const lines = source.split('\n')
  let i = 0
  while (i < lines.length) {
    const open = FENCE_OPEN_RE.exec(lines[i])
    if (!open) {
      i += 1
      continue
    }
    const closeRe = new RegExp(`^\\s*${open[1][0]}{${open[1].length},}\\s*$`)
    const start = i
    const body: string[] = []
    i += 1
    while (i < lines.length && !closeRe.test(lines[i])) {
      body.push(lines[i])
      i += 1
    }
    yield { start, end: i, body: body.join('\n') }
    i += 1
  }
}

/** 抽取文本中所有 SVG 围栏的内容：Word 导出据此预渲染内嵌图片。 */
export function svgFenceSources(source: string): string[] {
  const found: string[] = []
  if (!source) return found
  for (const range of fenceRanges(source)) {
    if (isSvgFence(range.body)) found.push(svgFenceKey(range.body))
  }
  return found
}

/** SVG 源文归一化键：围栏缩进与行首空白不影响同一图形的去重与查找。 */
export function svgFenceKey(code: string): string {
  return code
    .trim()
    .split('\n')
    .map((line) => line.trim())
    .join('\n')
}

const LINE_PREFIX_RE = /^\s{0,3}(?:#{1,6}\s+|>\s?|[-*+]\s+|\d+\.\s+)/

/** 列表摘要：把 Markdown 压成单行纯文本，围栏块整体剔除（SVG 成图时记作〔图〕），避免源码挤进题目卡片。 */
export function plainExcerpt(source: string): string {
  if (!source) return ''
  const lines = source.split('\n')
  const byStart = new Map([...fenceRanges(source)].map((range) => [range.start, range]))
  const out: string[] = []
  for (let i = 0; i < lines.length; i += 1) {
    const range = byStart.get(i)
    if (range) {
      if (isSvgFence(range.body) && renderSvgFigure(range.body)) out.push('〔图〕')
      i = range.end
      continue
    }
    if (!TABLE_SEP_LINE_RE.test(lines[i])) out.push(lines[i].replace(LINE_PREFIX_RE, ''))
  }
  return out
    .join(' ')
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\|/g, ' ')
    .replace(/\*\*|__|~~/g, '')
    .replace(/\s+/g, ' ')
    .trim()
}
