/** Markdown 渲染配置：正文与题目（题干 / 选项 / 答案 / 解析）必须共用同一套 GFM + LaTeX 规则。 */
import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import 'markdown-it-texmath/css/texmath.css'

/** 创建基础渲染器；正文渲染会在此基础上追加块行号标记，题目渲染直接使用返回值。 */
export function createMarkdown(): MarkdownIt {
  const markdown = new MarkdownIt({ html: false, linkify: true })
  markdown.use(texmath, {
    engine: katex,
    delimiters: 'dollars',
    katexOptions: { trust: false, throwOnError: false },
  })
  return markdown
}

/** 题目文本用的独立实例：不加块行号，避免给纯展示片段挂上编辑用的 data-line。 */
const renderer = createMarkdown()

/** 渲染一段 Markdown 片段，空输入返回空串。 */
export function renderMarkdown(source: string): string {
  return source ? renderer.render(source) : ''
}
