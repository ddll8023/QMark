/** 出题导出：按当前设置抽出的题目导出成 Word（标准 .docx，经 docx 库打包）或
 *  PDF（逐题渲染成图后用 jsPDF 按 A4 分页拼接）。
 *  两种导出共用同一内容口径：题干 + 选项；可选附带答案与解析（答案页/答案块远离题目）。
 *  Word 公式用 KaTeX 渲染成透明底图片内嵌，SVG 围栏同样渲染成图内嵌，显示效果与页面一致（渲染失败才回退原文）；
 *  PDF 复用页面渲染样式，公式与代码与作答区一致。 */
import MarkdownIt from 'markdown-it'
import katex from 'katex'
import { jsPDF } from 'jspdf'
import { toCanvas } from 'html-to-image'
import {
  AlignmentType,
  BorderStyle,
  Document,
  ImageRun,
  Packer,
  Paragraph,
  ShadingType,
  Table,
  TableCell,
  TableRow,
  TextRun,
  WidthType,
} from 'docx'
import type { ParagraphChild } from 'docx'
import type { QuestionDetail } from '../api/types'
import { isSvgFence, renderMarkdown, renderSvgFigure, svgFenceKey, svgFenceSources } from './markdown'
import {
  buildQuestionBody,
  createOffscreenHolder,
  downloadBlob,
  exportDateLabel,
  exportStamp,
} from './exportShared'

/** A4 竖版排版常量：内容宽 178mm（对应离屏块 673px）与 18mm 上下页边距。 */
const PAGE_W = 210
const PAGE_H = 297
const MARGIN_X = 16
const MARGIN_Y = 18
const CONTENT_W_MM = PAGE_W - MARGIN_X * 2
const PAGE_BOTTOM = PAGE_H - MARGIN_Y
const CONTENT_H_MM = PAGE_BOTTOM - MARGIN_Y
const BLOCK_GAP_MM = 5
const PIXEL_RATIO = 2

/** Word 字体与字号（字号单位为半磅）：正文 10.5pt、代码 9.5pt。 */
const WORD_FONT = { ascii: 'Calibri', hAnsi: 'Calibri', eastAsia: 'Microsoft YaHei' }
const CODE_FONT = { ascii: 'Consolas', hAnsi: 'Consolas', eastAsia: 'Microsoft YaHei' }
const BODY_SIZE = 21

/** Word 专用 Markdown 解析器：不启用 texmath / 代码卡片；正文只取 token 流转成 docx 段落。 */
const wordMarkdown = new MarkdownIt({ html: false, linkify: true })

type MdToken = ReturnType<MarkdownIt['parse']>[number]
type DocBlock = Paragraph | Table

interface RunStyle {
  bold?: boolean
  italics?: boolean
  code?: boolean
  color?: string
  size?: number
}

function run(text: string, style: RunStyle = {}): TextRun {
  return new TextRun({
    text,
    bold: style.bold,
    italics: style.italics,
    font: style.code ? CODE_FONT : WORD_FONT,
    size: style.size ?? BODY_SIZE,
    color: style.color,
  })
}

/**
 * 渲染前保护数学片段：跳过围栏代码块与行内代码，把成对 `$$...$$` / `$...$` 换成占位符，
 * 避免 markdown-it 把 LaTeX 里的反斜杠、星号与下划线当 Markdown 语法消耗掉。
 */
function protectMath(source: string): { text: string; math: string[] } {
  const math: string[] = []
  let out = ''
  let index = 0
  while (index < source.length) {
    if (index === 0 || source[index - 1] === '\n') {
      const lineEnd = source.indexOf('\n', index)
      const line = source.slice(index, lineEnd === -1 ? source.length : lineEnd)
      const fence = /^\s*(```+|~~~+)/.exec(line)
      if (fence) {
        const marker = fence[1].slice(0, 3)
        const close = new RegExp(`^\\s*${marker}`)
        let cursor = index
        let first = true
        while (cursor < source.length) {
          const end = source.indexOf('\n', cursor)
          const next = end === -1 ? source.length : end + 1
          const blockLine = source.slice(cursor, end === -1 ? source.length : end)
          out += source.slice(cursor, next)
          cursor = next
          const isClose = !first && close.test(blockLine)
          first = false
          if (isClose) break
        }
        index = cursor
        continue
      }
    }
    if (source[index] === '`') {
      let end = index + 1
      while (end < source.length && source[end] !== '`' && source[end] !== '\n') end += 1
      const next = Math.min(end + 1, source.length)
      out += source.slice(index, next)
      index = next
      continue
    }
    if (source[index] === '$' && source[index - 1] !== '\\') {
      const block = source.startsWith('$$', index)
      const openLen = block ? 2 : 1
      const end = block ? source.indexOf('$$', index + 2) : findInlineDollar(source, index + 1)
      if (end !== -1) {
        math.push(source.slice(index, end + openLen))
        out += `QMATHPH${math.length - 1}END`
        index = end + openLen
        continue
      }
    }
    out += source[index]
    index += 1
  }
  return { text: out, math }
}

/** 行内 `$...$` 的闭合位置：不跨行，且跳过转义的 `\$`。 */
function findInlineDollar(source: string, from: number): number {
  for (let i = from; i < source.length; i += 1) {
    if (source[i] === '\n') return -1
    if (source[i] === '$' && source[i - 1] !== '\\') return i
  }
  return -1
}

/** Word 内嵌图片：data 为 PNG 字节，宽高按 96dpi 像素与正文 10.5pt 对齐；公式与 SVG 图形共用。 */
interface MathImage {
  data: Uint8Array
  width: number
  height: number
}

type MathImages = Map<string, MathImage>

/** 收集所有需渲染的数学片段（含答案与解析，随 withAnswer 决定），按原文去重。 */
function collectMathSources(questions: QuestionDetail[], withAnswer: boolean): string[] {
  const sources = new Set<string>()
  const collect = (text: string): void => {
    for (const item of protectMath(text).math) sources.add(item)
  }
  for (const question of questions) {
    collect(question.stem)
    for (const option of question.options) collect(option.content)
    if (withAnswer) {
      collect(question.answer)
      collect(question.analysis)
    }
  }
  return [...sources]
}

/**
 * 用 KaTeX 把单个数学片段渲染成透明底 PNG（3 倍像素密度）：
 * 公式在离屏节点按与正文同字号排版，等字体就绪后截图，失败返回 null 由调用方回退原文。
 */
async function renderMathImage(source: string): Promise<MathImage | null> {
  const display = source.startsWith('$$')
  const latex = (display ? source.slice(2, -2) : source.slice(1, -1)).trim()
  if (!latex) return null
  const holder = createOffscreenHolder()
  const body = document.createElement('div')
  // 留白避免上标、分式等超出行盒的内容被截图边界裁掉
  body.style.cssText = 'display:inline-block;padding:6px 4px;background:transparent;color:#1d1d1f;font-size:14px;line-height:normal;'
  holder.appendChild(body)
  try {
    body.innerHTML = katex.renderToString(latex, { displayMode: display, throwOnError: false, output: 'html' })
    void body.offsetHeight
    await document.fonts.ready
    const canvas = await toCanvas(body, { pixelRatio: 3 })
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'))
    if (!blob) return null
    return {
      data: new Uint8Array(await blob.arrayBuffer()),
      width: Math.max(1, Math.round(body.offsetWidth)),
      height: Math.max(1, Math.round(body.offsetHeight)),
    }
  } catch {
    return null
  } finally {
    holder.remove()
  }
}

async function renderMathImages(questions: QuestionDetail[], withAnswer: boolean): Promise<MathImages> {
  const images: MathImages = new Map()
  for (const source of collectMathSources(questions, withAnswer)) {
    const image = await renderMathImage(source)
    if (image) images.set(source, image)
  }
  for (const source of collectSvgSources(questions, withAnswer)) {
    const image = await renderSvgImage(source)
    if (image) images.set(source, image)
  }
  return images
}

/** 收集需内嵌的 SVG 围栏源文（含答案与解析，随 withAnswer 决定），按源文去重。 */
function collectSvgSources(questions: QuestionDetail[], withAnswer: boolean): string[] {
  const sources = new Set<string>()
  const collect = (text: string): void => {
    for (const source of svgFenceSources(text)) sources.add(source)
  }
  for (const question of questions) {
    collect(question.stem)
    for (const option of question.options) collect(option.content)
    if (withAnswer) {
      collect(question.answer)
      collect(question.analysis)
    }
  }
  return [...sources]
}

/** 把单个 SVG 围栏渲染成透明底 PNG（3 倍像素密度）：限宽到 Word 正文宽，失败返回 null 由调用方回退代码段落。 */
async function renderSvgImage(source: string): Promise<MathImage | null> {
  const figure = renderSvgFigure(source)
  if (!figure) return null
  const holder = createOffscreenHolder()
  const body = document.createElement('div')
  // 限宽而非定宽：小图保持原尺寸，大图不超过 Word 正文宽度（约 673px @96dpi）
  body.style.cssText = 'display:inline-block;max-width:640px;background:transparent;'
  holder.appendChild(body)
  try {
    body.innerHTML = figure
    void body.offsetHeight
    await document.fonts.ready
    const canvas = await toCanvas(body, { pixelRatio: 3 })
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'))
    if (!blob) return null
    return {
      data: new Uint8Array(await blob.arrayBuffer()),
      width: Math.max(1, Math.round(body.offsetWidth)),
      height: Math.max(1, Math.round(body.offsetHeight)),
    }
  } catch {
    return null
  } finally {
    holder.remove()
  }
}

/** 把文本里的公式占位符拆成「文字 run / 公式图片 run」；对应图片缺失时回退为 LaTeX 原文。 */
function pushMathText(
  out: ParagraphChild[],
  text: string,
  math: string[],
  images: MathImages,
  style: RunStyle,
): void {
  for (const part of text.split(/(QMATHPH\d+END)/g)) {
    if (!part) continue
    const match = /^QMATHPH(\d+)END$/.exec(part)
    if (!match) {
      out.push(run(part, style))
      continue
    }
    const source = math[Number(match[1])]
    const image = source ? images.get(source) : undefined
    if (image) {
      out.push(
        new ImageRun({
          type: 'png',
          data: image.data,
          transformation: { width: image.width, height: image.height },
        }),
      )
    } else if (source) {
      out.push(run(source, style))
    }
  }
}

/** 段落内只有一条独立公式（`$$...$$`）时用于居中排版。 */
function isSoleDisplayMath(children: MdToken[], math: string[]): boolean {
  if (children.length !== 1 || children[0].type !== 'text') return false
  const match = /^QMATHPH(\d+)END$/.exec(children[0].content.trim())
  if (!match) return false
  return (math[Number(match[1])] ?? '').startsWith('$$')
}

function inlineToRuns(
  tokens: MdToken[],
  math: string[],
  images: MathImages,
  base: { bold?: boolean; size?: number } = {},
): ParagraphChild[] {
  const runs: ParagraphChild[] = []
  let bold = 0
  let italics = 0
  let link = 0
  for (const token of tokens) {
    switch (token.type) {
      case 'strong_open':
        bold += 1
        break
      case 'strong_close':
        bold = Math.max(0, bold - 1)
        break
      case 'em_open':
        italics += 1
        break
      case 'em_close':
        italics = Math.max(0, italics - 1)
        break
      case 'link_open':
        link += 1
        break
      case 'link_close':
        link = Math.max(0, link - 1)
        break
      case 'text':
        pushMathText(runs, token.content, math, images, {
          bold: base.bold || bold > 0,
          italics: italics > 0,
          color: link > 0 ? '0071E3' : undefined,
          size: base.size,
        })
        break
      case 'code_inline':
        runs.push(run(token.content, { code: true, size: base.size }))
        break
      case 'softbreak':
        runs.push(run(' ', { size: base.size }))
        break
      case 'hardbreak':
        runs.push(new TextRun({ break: 1 }))
        break
      case 'image': {
        const alt = token.content || token.attrGet('src') || '图片'
        runs.push(run(`[图片：${alt}]`, { italics: true, color: '6E6E73', size: base.size }))
        break
      }
      default:
        if (token.content) {
          pushMathText(runs, token.content, math, images, { bold: base.bold, size: base.size })
        }
        break
    }
  }
  return runs
}

/** 把一段 Markdown 转成 docx 段落 / 表格；lead 非空时并入首个段落（题干题号），首块不是段落则单独成段。 */
function markdownToDocx(source: string, images: MathImages, lead?: TextRun[]): DocBlock[] {
  const { text, math } = protectMath(source)
  return blocksFromTokens(wordMarkdown.parse(text, {}), math, images, lead)
}

function blocksFromTokens(tokens: MdToken[], math: string[], images: MathImages, lead?: TextRun[]): DocBlock[] {
  const out: DocBlock[] = []
  let leadRuns = lead
  const takeLead = (): TextRun[] => {
    const value = leadRuns ?? []
    leadRuns = undefined
    return value
  }
  const flushLead = (): void => {
    if (leadRuns) out.push(new Paragraph({ children: takeLead(), spacing: { after: 80 } }))
  }

  const listStack: { ordered: boolean; counter: number }[] = []
  let quoteDepth = 0
  let listItemPrefix: TextRun[] | null = null
  let index = 0

  while (index < tokens.length) {
    const token = tokens[index]
    switch (token.type) {
      case 'paragraph_open': {
        let next = index + 1
        let children: MdToken[] = []
        if (tokens[next]?.type === 'inline') {
          children = tokens[next].children ?? []
          next += 1
        }
        if (tokens[next]?.type === 'paragraph_close') next += 1
        const prefix = [...takeLead(), ...(listItemPrefix ?? [])]
        listItemPrefix = null
        const indentLeft = 360 * Math.min(listStack.length + quoteDepth, 4)
        const soleDisplay = isSoleDisplayMath(children, math)
        out.push(
          new Paragraph({
            children: [...prefix, ...inlineToRuns(children, math, images)],
            spacing: { after: soleDisplay ? 120 : 80 },
            alignment: soleDisplay ? AlignmentType.CENTER : undefined,
            indent: indentLeft ? { left: indentLeft } : undefined,
          }),
        )
        index = next
        continue
      }
      case 'heading_open': {
        const size = token.tag === 'h1' ? 28 : token.tag === 'h2' ? 26 : 24
        let next = index + 1
        let children: MdToken[] = []
        if (tokens[next]?.type === 'inline') {
          children = tokens[next].children ?? []
          next += 1
        }
        if (tokens[next]?.type === 'heading_close') next += 1
        out.push(
          new Paragraph({
            children: [...takeLead(), ...inlineToRuns(children, math, images, { bold: true, size })],
            spacing: { before: 160, after: 100 },
          }),
        )
        index = next
        continue
      }
      case 'fence':
      case 'code_block': {
        flushLead()
        const code = token.content.replace(/\n$/, '')
        // SVG 围栏：与页面渲染同口径出图形，图片由导出前的预渲染阶段生成（仅 fence，缩进代码块不查图）
        const svgImage =
          token.type === 'fence' && isSvgFence(code) ? images.get(svgFenceKey(code)) : undefined
        if (svgImage) {
          out.push(
            new Paragraph({
              children: [
                new ImageRun({
                  type: 'png',
                  data: svgImage.data,
                  transformation: { width: svgImage.width, height: svgImage.height },
                }),
              ],
              alignment: AlignmentType.CENTER,
              spacing: { before: 80, after: 120 },
            }),
          )
          index += 1
          continue
        }
        const lines = code.split('\n')
        const children: TextRun[] = lines.map(
          (line, lineIndex) =>
            new TextRun({
              text: line || ' ',
              font: CODE_FONT,
              size: 19,
              break: lineIndex > 0 ? 1 : undefined,
            }),
        )
        out.push(
          new Paragraph({
            children,
            shading: { type: ShadingType.CLEAR, fill: 'F6F6F8', color: 'auto' },
            spacing: { before: 80, after: 120 },
          }),
        )
        index += 1
        continue
      }
      case 'table_open': {
        flushLead()
        const rows: TableRow[] = []
        let cells: TableCell[] | null = null
        let header = false
        let cursor = index + 1
        while (cursor < tokens.length && tokens[cursor].type !== 'table_close') {
          const cellToken = tokens[cursor]
          if (cellToken.type === 'thead_open') header = true
          else if (cellToken.type === 'thead_close') header = false
          else if (cellToken.type === 'tr_open') cells = []
          else if (cellToken.type === 'tr_close') {
            if (cells && cells.length) rows.push(new TableRow({ children: cells, tableHeader: header }))
            cells = null
          } else if (cellToken.type === 'th_open' || cellToken.type === 'td_open') {
            const inline = tokens[cursor + 1]
            const inlineChildren = inline && inline.type === 'inline' ? inline.children ?? [] : []
            const cellRuns = inlineToRuns(inlineChildren, math, images)
            cells?.push(
              new TableCell({
                children: [new Paragraph({ children: cellRuns.length ? cellRuns : [run('')], spacing: { after: 0 } })],
                shading:
                  cellToken.type === 'th_open'
                    ? { type: ShadingType.CLEAR, fill: 'F2F2F4', color: 'auto' }
                    : undefined,
              }),
            )
            cursor += 2
            continue
          }
          cursor += 1
        }
        const tableBorder = { style: BorderStyle.SINGLE, size: 4, color: '9A9A9F' }
        out.push(
          new Table({
            rows,
            width: { size: 100, type: WidthType.PERCENTAGE },
            borders: {
              top: tableBorder,
              bottom: tableBorder,
              left: tableBorder,
              right: tableBorder,
              insideHorizontal: tableBorder,
              insideVertical: tableBorder,
            },
          }),
        )
        index = cursor + 1
        continue
      }
      case 'bullet_list_open':
        flushLead()
        listStack.push({ ordered: false, counter: 0 })
        index += 1
        continue
      case 'ordered_list_open':
        flushLead()
        listStack.push({ ordered: true, counter: 0 })
        index += 1
        continue
      case 'bullet_list_close':
      case 'ordered_list_close':
        listStack.pop()
        index += 1
        continue
      case 'list_item_open': {
        const top = listStack[listStack.length - 1]
        if (top) {
          top.counter += 1
          listItemPrefix = [run(top.ordered ? `${top.counter}. ` : '• ', { bold: true })]
        }
        index += 1
        continue
      }
      case 'list_item_close':
        listItemPrefix = null
        index += 1
        continue
      case 'blockquote_open':
        flushLead()
        quoteDepth += 1
        index += 1
        continue
      case 'blockquote_close':
        quoteDepth = Math.max(0, quoteDepth - 1)
        index += 1
        continue
      case 'hr':
        flushLead()
        out.push(
          new Paragraph({
            children: [],
            border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: 'D0D0D4', space: 1 } },
            spacing: { before: 120, after: 120 },
          }),
        )
        index += 1
        continue
      default:
        index += 1
    }
  }
  return out
}

/** 选项段落：粗体标识 + 行内渲染正文，左缩进与题干正文错开。 */
function optionParagraphs(options: { key: string; content: string }[], images: MathImages): Paragraph[] {
  return options.map((option) => {
    const { text, math } = protectMath(option.content.trim())
    const inlineToken = wordMarkdown.parseInline(text, {})[0]
    const children = inlineToken?.children ?? []
    return new Paragraph({
      children: [run(`${option.key}. `, { bold: true }), ...inlineToRuns(children, math, images)],
      spacing: { after: 60 },
      indent: { left: 360 },
    })
  })
}

function buildWordDocument(questions: QuestionDetail[], withAnswer: boolean, images: MathImages): Document {
  const children: DocBlock[] = []
  children.push(
    new Paragraph({ children: [run('出题练习', { bold: true, size: 32 })], spacing: { after: 60 } }),
  )
  children.push(
    new Paragraph({
      children: [run(`共 ${questions.length} 题 · ${exportDateLabel()}`, { size: 18, color: '8A8A8F' })],
      spacing: { after: 240 },
    }),
  )

  questions.forEach((question, index) => {
    children.push(...markdownToDocx(question.stem, images, [run(`${index + 1}. `, { bold: true })]))
    if (question.options.length) children.push(...optionParagraphs(question.options, images))
    children.push(new Paragraph({ children: [], spacing: { after: 100 } }))
  })

  if (withAnswer) {
    children.push(
      new Paragraph({
        pageBreakBefore: true,
        children: [run('答案与解析', { bold: true, size: 28 })],
        spacing: { after: 160 },
      }),
    )
    questions.forEach((question, index) => {
      children.push(
        new Paragraph({
          children: [run(`第 ${index + 1} 题`, { bold: true, size: 20, color: '6E6E73' })],
          spacing: { before: 120, after: 60 },
        }),
      )
      if (question.options.length) {
        children.push(
          new Paragraph({
            children: [run('答案：', { bold: true }), run(question.answer)],
            spacing: { after: 60 },
          }),
        )
      } else {
        children.push(...markdownToDocx(question.answer, images, [run('参考答案：', { bold: true })]))
      }
      if (question.analysis.trim()) {
        children.push(...markdownToDocx(question.analysis, images, [run('解析：', { bold: true, color: '6E6E73' })]))
      }
    })
  }

  return new Document({
    creator: 'QMark',
    title: '出题练习',
    sections: [
      {
        properties: { page: { margin: { top: 1134, bottom: 1134, left: 907, right: 907 } } },
        children,
      },
    ],
  })
}

/** 导出 Word（标准 .docx，Word / WPS 均可直接打开）；公式以 KaTeX 渲染图内嵌，withAnswer 为 false 时只含题干与选项。 */
export async function exportQuizWord(questions: QuestionDetail[], withAnswer: boolean): Promise<void> {
  const images = await renderMathImages(questions, withAnswer)
  const blob = await Packer.toBlob(buildWordDocument(questions, withAnswer, images))
  downloadBlob(blob, `出题练习-${exportStamp()}.docx`)
}

/** 构造 PDF 块：标题块、逐题块，可选答案页；每个块都是固定宽度的独立 DOM，便于单独测量与分页。 */
function buildPdfBlocks(questions: QuestionDetail[], withAnswer: boolean): HTMLElement[] {
  const blocks: HTMLElement[] = []

  const title = document.createElement('div')
  title.className = 'qm-pdf-block qm-pdf-title'
  title.innerHTML = `<h1>出题练习</h1><p>共 ${questions.length} 题 · ${exportDateLabel()}</p>`
  blocks.push(title)

  questions.forEach((question, index) => {
    const block = document.createElement('div')
    block.className = 'qm-pdf-block'
    block.appendChild(buildQuestionBody(question, { number: index + 1 }))
    blocks.push(block)
  })

  if (withAnswer) {
    const heading = document.createElement('div')
    heading.className = 'qm-pdf-block qm-pdf-title qm-pdf-answer-start'
    heading.innerHTML = '<h1>答案与解析</h1>'
    blocks.push(heading)

    questions.forEach((question, index) => {
      const block = document.createElement('div')
      block.className = 'qm-pdf-block'
      const box = document.createElement('div')
      box.className = 'qm-qb-answer'
      const titleEl = document.createElement('h3')
      titleEl.textContent = `第 ${index + 1} 题`
      box.appendChild(titleEl)

      const prose = document.createElement('div')
      prose.className = 'qm-qb-prose'
      if (question.options.length) {
        const p = document.createElement('p')
        const label = document.createElement('strong')
        label.textContent = '答案：'
        p.append(label, document.createTextNode(question.answer))
        prose.appendChild(p)
      } else {
        prose.innerHTML = renderMarkdown(question.answer)
      }
      box.appendChild(prose)

      if (question.analysis.trim()) {
        const analysis = document.createElement('div')
        analysis.className = 'qm-qb-analysis'
        analysis.innerHTML = renderMarkdown(question.analysis)
        box.appendChild(analysis)
      }
      block.appendChild(box)
      blocks.push(block)
    })
  }

  return blocks
}

/** 导出 PDF：题目逐块渲染成 2x 位图按 A4 流式排页（单块超页按页高切片）；文本不可选但公式与代码保真。 */
export async function exportQuizPdf(questions: QuestionDetail[], withAnswer: boolean): Promise<void> {
  const pdf = new jsPDF({ unit: 'mm', format: 'a4', orientation: 'portrait' })
  const blocks = buildPdfBlocks(questions, withAnswer)

  const holder = createOffscreenHolder()
  for (const block of blocks) holder.appendChild(block)

  let cursorY = MARGIN_Y
  try {
    // 先强制布局触发字体请求，等字体就绪再逐块截图，避免 KaTeX 按回退字体排版
    void holder.offsetHeight
    await document.fonts.ready

    for (const block of blocks) {
      // 答案页单独起页
      if (block.classList.contains('qm-pdf-answer-start') && cursorY > MARGIN_Y) {
        pdf.addPage()
        cursorY = MARGIN_Y
      }
      const skipFonts = !block.querySelector('.katex')
      const canvas = await toCanvas(block, { pixelRatio: PIXEL_RATIO, skipFonts })
      // 以画布实际宽度换算 mm/px：超长块被 html-to-image 自动缩放时画布变窄，按宽对齐后等比缩小而不拉伸
      const mmPerPx = CONTENT_W_MM / canvas.width
      const heightMm = canvas.height * mmPerPx

      if (heightMm <= CONTENT_H_MM) {
        if (cursorY + heightMm > PAGE_BOTTOM) {
          pdf.addPage()
          cursorY = MARGIN_Y
        }
        pdf.addImage(canvas, 'PNG', MARGIN_X, cursorY, CONTENT_W_MM, heightMm)
        cursorY += heightMm + BLOCK_GAP_MM
        continue
      }

      // 单块超过一页：按当前页剩余高度切片续画，避免整块被缩成不可读或直接截断
      let offset = 0
      while (offset < canvas.height) {
        const availablePx = Math.floor((PAGE_BOTTOM - cursorY) / mmPerPx)
        const slicePx = Math.min(availablePx, canvas.height - offset)
        if (slicePx <= 0) {
          pdf.addPage()
          cursorY = MARGIN_Y
          continue
        }
        const part = document.createElement('canvas')
        part.width = canvas.width
        part.height = slicePx
        const ctx = part.getContext('2d')
        if (!ctx) throw new Error('无法创建画布上下文')
        ctx.drawImage(canvas, 0, offset, canvas.width, slicePx, 0, 0, canvas.width, slicePx)
        const sliceMm = slicePx * mmPerPx
        pdf.addImage(part, 'PNG', MARGIN_X, cursorY, CONTENT_W_MM, sliceMm)
        offset += slicePx
        cursorY += sliceMm
        if (offset < canvas.height) {
          pdf.addPage()
          cursorY = MARGIN_Y
        }
      }
      cursorY += BLOCK_GAP_MM
    }
  } finally {
    holder.remove()
  }

  const pageCount = pdf.getNumberOfPages()
  for (let page = 1; page <= pageCount; page += 1) {
    pdf.setPage(page)
    pdf.setFontSize(9)
    pdf.setTextColor(150)
    pdf.text(`${page} / ${pageCount}`, PAGE_W - MARGIN_X, PAGE_H - 8, { align: 'right' })
  }
  pdf.save(`出题练习-${exportStamp()}.pdf`)
}
