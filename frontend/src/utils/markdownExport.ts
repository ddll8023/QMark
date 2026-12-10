/** 单篇文档导出：剥离章节锚点标记、按标题生成安全文件名并触发浏览器下载。 */

/** 与后端 outline.py 同口径：围栏只认 ``` / ~~~ 起首三字符，进出成对才切换状态。 */
const FENCE_RE = /^\s*(```+|~~~+)/
/** 章节锚点行：标题下方紧邻的一行 HTML 注释，渲染不可见，只承载章节身份。 */
const ANCHOR_RE = /^\s*<!--\s*qmark-anchor:\s*[0-9a-fA-F-]{36}\s*-->\s*$/
/** 文件名里不能保留的字符：Windows 全量非法集 + 控制符，统一替为连字符。 */
const UNSAFE_NAME_RE = /[\\/:*?"<>|\u0000-\u001f]/g

/**
 * 去掉正文中的章节锚点行，代码围栏内的同样内容保持原样。
 *
 * 锚点是 QMark 的章节身份（题目关联挂在它上面），导出给外部工具时只是噪音；
 * 保留与否由调用方按用户选择决定，这里只负责剥离，不合并因删行产生的空行。
 */
export function stripAnchors(source: string): string {
  const kept: string[] = []
  let fence = ''
  for (const line of source.split(/\r?\n/)) {
    const fenceMatch = FENCE_RE.exec(line)
    if (fenceMatch !== null) {
      const marker = fenceMatch[1].slice(0, 3)
      if (!fence) fence = marker
      else if (marker === fence) fence = ''
      kept.push(line)
      continue
    }
    if (fence) {
      kept.push(line)
      continue
    }
    if (ANCHOR_RE.test(line)) continue
    kept.push(line)
  }
  return kept.join('\n')
}

/** 由标题推出下载文件名：非法字符替成连字符并压掉重复，去掉首尾的点和空白，空标题回退「未命名文档」。 */
export function markdownFileName(title: string): string {
  const cleaned = title
    .replace(UNSAFE_NAME_RE, '-')
    .replace(/-{2,}/g, '-')
    .replace(/^[-.\s]+|[-.\s]+$/g, '')
  return `${cleaned || '未命名文档'}.md`
}

/** 以 Markdown 类型下载一份正文，返回实际使用的文件名供提示。 */
export function downloadMarkdown(title: string, body: string): string {
  const name = markdownFileName(title)
  const url = URL.createObjectURL(new Blob([body], { type: 'text/markdown;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  document.body.appendChild(link)
  link.click()
  link.remove()
  // 立即 revoke 会让部分浏览器的下载落空，留到下一轮事件循环之后再释放
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  return name
}
