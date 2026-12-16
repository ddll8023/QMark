/** 导出共享工具：题目正文 DOM（复制卡片与 PDF 分块共用）、离屏测量容器、Blob 下载与导出时间戳。 */
import { renderMarkdown } from './markdown'

/** 导出所需的最小题目结构：题干与选项。 */
export interface CopyableQuestion {
  stem: string
  options: { key: string; content: string }[]
}

function pad2(value: number): string {
  return String(value).padStart(2, '0')
}

/** 文件名时间戳：本地时间 YYYYMMDD-HHmm。 */
export function exportStamp(date = new Date()): string {
  return `${date.getFullYear()}${pad2(date.getMonth() + 1)}${pad2(date.getDate())}-${pad2(date.getHours())}${pad2(date.getMinutes())}`
}

/** 导出内容里的日期标注。 */
export function exportDateLabel(date = new Date()): string {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`
}

/** 离屏容器：放在视口外参与布局与截图，调用方在截取结束后移除。 */
export function createOffscreenHolder(): HTMLDivElement {
  const holder = document.createElement('div')
  holder.setAttribute('aria-hidden', 'true')
  holder.style.cssText = 'position:fixed;left:-10000px;top:0;pointer-events:none;'
  document.body.appendChild(holder)
  return holder
}

/**
 * 题目正文 DOM：题干（`.qm-qb-stem`）+ 选项列表（`.qm-qb-options`），复用页面同一套 Markdown 渲染。
 * 传 `number` 时把题号并入题干首段；首块不是段落时题号单独一行，避免拆坏块级结构。
 */
export function buildQuestionBody(question: CopyableQuestion, options: { number?: number } = {}): DocumentFragment {
  const fragment = document.createDocumentFragment()

  const stem = document.createElement('div')
  stem.className = 'qm-qb-stem'
  stem.innerHTML = renderMarkdown(question.stem)
  if (options.number !== undefined) {
    const first = stem.firstElementChild
    if (first && first.tagName === 'P') {
      first.insertAdjacentHTML('afterbegin', `<strong class="qm-pdf-no">${options.number}.</strong> `)
    } else {
      stem.insertAdjacentHTML('afterbegin', `<p><strong class="qm-pdf-no">${options.number}.</strong></p>`)
    }
  }
  fragment.appendChild(stem)

  if (question.options.length) {
    const list = document.createElement('div')
    list.className = 'qm-qb-options'
    for (const option of question.options) {
      const row = document.createElement('div')
      row.className = 'qm-qb-option'
      const key = document.createElement('span')
      key.className = 'qm-qb-option-key'
      key.textContent = option.key
      const body = document.createElement('span')
      body.className = 'qm-qb-option-body'
      body.innerHTML = renderMarkdown(option.content)
      row.append(key, body)
      list.appendChild(row)
    }
    fragment.appendChild(list)
  }

  return fragment
}

/** 触发浏览器下载：Blob → 临时 object URL → a[download]；延后释放 URL，避免部分浏览器下载落空。 */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
