/** 列表与文档头共用的展示格式化：相对时间与字数。 */
const DAY = 24 * 60 * 60 * 1000

/** 后端写入无时区 UTC，补齐 Z 后再按本地时区解析。 */
function toDate(value) {
  if (!value) return null
  const text = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`
  const date = new Date(text)
  return Number.isNaN(date.getTime()) ? null : date
}

export function relativeTime(value) {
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

/** 精确时间，用于悬停提示等需要无歧义表达的场景。 */
export function absoluteTime(value) {
  const date = toDate(value)
  if (!date) return ''
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function formatWords(count) {
  const value = Number(count) || 0
  return value ? `${value.toLocaleString('zh-CN')} 字` : '空文档'
}
