/** 列表与文档头共用的展示格式化：相对时间与字数。 */
const DAY = 24 * 60 * 60 * 1000

/** 后端写入无时区 UTC，补齐 Z 后再按本地时区解析。 */
function toDate(value: string | null | undefined): Date | null {
  if (!value) return null
  const text = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`
  const date = new Date(text)
  return Number.isNaN(date.getTime()) ? null : date
}

export function relativeTime(value: string | null | undefined): string {
  const date = toDate(value)
  if (!date) return ''
  const diff = Date.now() - date.getTime()
  if (diff < 60 * 1000) return '刚刚'
  if (diff < 60 * 60 * 1000) return `${Math.floor(diff / 60000)} 分钟前`
  if (diff < DAY) return `${Math.floor(diff / 3600000)} 小时前`
  const days = Math.floor(diff / DAY)
  if (days === 1) return '昨天'
  if (days < 7) return `${days} 天前`
  const month = date.getMonth() + 1
  if (date.getFullYear() === new Date().getFullYear()) return `${month} 月 ${date.getDate()} 日`
  return `${date.getFullYear()}-${String(month).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

export function formatWords(count: number | null | undefined): string {
  const value = Number(count) || 0
  return value ? `${value.toLocaleString('zh-CN')} 字` : '空文档'
}
