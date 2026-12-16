/** 题目复制：只复制题干与选项（不含答案、解析与题号分类），支持 Markdown 文本与固定浅色卡片图片两种形态。
 *  图片路径用离屏卡片 + html-to-image 转 PNG，避免把深色主题与阅读字号设置带进分享图。 */
import { toBlob } from 'html-to-image'
import { buildQuestionBody, createOffscreenHolder } from './exportShared'
import type { CopyableQuestion } from './exportShared'

/** 与后端 outline.py 同口径的围栏标记：只认行首三个以上的 ``` / ~~~。 */
const FENCE_RE = /^\s*(```+|~~~+)/

/** 选项续行补两空格硬换行，避免相邻选项被 Markdown 合并成一段；围栏代码块内保持原样（尾随空格会改写代码）。 */
function hardWrapLines(content: string): string {
  const lines = content.trim().split('\n')
  let fence = ''
  return lines
    .map((line, index) => {
      const marker = FENCE_RE.exec(line)?.[1]?.slice(0, 3) ?? ''
      if (marker) {
        if (!fence) fence = marker
        else if (marker === fence) fence = ''
        return line
      }
      if (fence || index === lines.length - 1) return line
      return `${line}  `
    })
    .join('\n')
}

/**
 * 生成 Markdown 文本：题干保留原样（可继续被 Markdown 解析器渲染），
 * 选项每项一行并以两空格硬换行收尾，围栏代码块内部不改写。
 */
export function buildQuestionMarkdown(question: CopyableQuestion): string {
  const stem = question.stem.trim()
  const options = question.options
    .map((option) => `${option.key}. ${hardWrapLines(option.content)}`)
    .join('  \n')
  return [stem, options].filter(Boolean).join('\n\n')
}

/** 构造与作答区同构的卡片：卡片带 `.qm-copy-card` 固定浅色外观，不继承主题与阅读字号。 */
function buildCopyCard(question: CopyableQuestion): HTMLElement {
  const card = document.createElement('div')
  card.className = 'qm-copy-card'
  card.appendChild(buildQuestionBody(question))
  return card
}

/** 把题干与选项渲染成固定浅色卡片并作为 PNG 写入剪贴板；不含答案与解析。 */
export async function copyQuestionImage(question: CopyableQuestion): Promise<void> {
  if (typeof ClipboardItem === 'undefined' || !navigator.clipboard?.write) {
    throw new Error('当前浏览器不支持复制图片')
  }
  const holder = createOffscreenHolder()
  const card = buildCopyCard(question)
  holder.appendChild(card)

  // 截图生成包成 Promise 交给 ClipboardItem：clipboard.write 要在点击的用户手势同步栈内发起
  // （Safari 要求），而截图需等字体与 html-to-image 完成，不能先 await 再 write。
  const produce = async (): Promise<string | Blob> => {
    try {
      // 先强制一次布局触发字体请求，再等字体就绪：KaTeX 依赖专用字体，未就绪会按回退字体排版导致公式错位
      void card.offsetHeight
      await document.fonts.ready
      const blob = await toBlob(card, {
        pixelRatio: 2,
        // 无公式时无需内嵌 KaTeX 字体；有公式时由 html-to-image 只嵌入实际用到的字体
        skipFonts: !card.querySelector('.katex'),
      })
      if (!blob) throw new Error('图片生成失败')
      return blob
    } finally {
      holder.remove()
    }
  }

  try {
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': produce() })])
  } catch (cause) {
    holder.remove()
    throw cause
  }
}
