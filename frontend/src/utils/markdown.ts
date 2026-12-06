/** Markdown 渲染配置：正文与题目（题干 / 选项 / 答案 / 解析）必须共用同一套 GFM + LaTeX + 安全 SVG 规则。 */
import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import 'markdown-it-texmath/css/texmath.css'

const SAFE_SVG_DATA_RE = /^data:image\/svg\+xml[;,]/i
const SVG_OPEN_RE = /^<svg(?:\s|>|\/|$)/i
const SVG_CLOSE_RE = /<\/svg>/i
const SVG_INLINE_RE = /^<svg\b[^>]*>[\s\S]*?<\/svg>/i
const DANGEROUS_URI_RE = /^\s*(?:javascript:|data:text\/html)/i

/** 清洗内联 SVG：剔除脚本、外部对象、事件属性与危险链接，其余 HTML 仍由 html:false 拦截。 */
function sanitizeSvg(raw: string): string | null {
  if (typeof DOMParser === 'undefined') return null
  const doc = new DOMParser().parseFromString(raw.trim(), 'image/svg+xml')
  if (doc.querySelector('parsererror')) return null
  const root = doc.documentElement
  if (!root || root.tagName.toLowerCase() !== 'svg') return null

  root.querySelectorAll('script, foreignObject').forEach((node) => node.remove())
  const all = [root, ...root.querySelectorAll('*')]
  for (const el of all) {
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
    const clean = sanitizeSvg(raw)
    if (!clean) return false
    if (silent) return true

    const token = state.push('html_block', '', 0)
    token.map = [startLine, nextLine + 1]
    token.content = `<div class="qm-svg-wrap">${clean}</div>\n`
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

/** 创建基础渲染器；正文渲染会在此基础上追加块行号标记，题目渲染直接使用返回值。 */
export function createMarkdown(): MarkdownIt {
  const markdown = new MarkdownIt({ html: false, linkify: true })
  markdown.use(texmath, {
    engine: katex,
    delimiters: 'dollars',
    katexOptions: { trust: false, throwOnError: false },
  })
  registerSafeSvg(markdown)
  return markdown
}

/** 题目文本用的独立实例：不加块行号，避免给纯展示片段挂上编辑用的 data-line。 */
const renderer = createMarkdown()

/** 渲染一段 Markdown 片段，空输入返回空串。 */
export function renderMarkdown(source: string): string {
  return source ? renderer.render(source) : ''
}
