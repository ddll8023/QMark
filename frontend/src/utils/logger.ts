/** 前端日志出口：开发期全级别写控制台；生产只保留 error，并裁到可公开的诊断字段。 */
type LogLevel = 'debug' | 'info' | 'warn' | 'error'

const PREFIX = '[qmark]'

const devEnabled: boolean = import.meta.env.DEV

/** 生产可保留的字段：不含堆栈与任意上下文，避免把内部细节或用户内容带进控制台。 */
const PRODUCTION_KEYS = new Set(['kind', 'status', 'requestId'])

function emit(level: LogLevel, message: string, context?: Record<string, unknown>): void {
  if (devEnabled) {
    if (context) console[level](`${PREFIX} ${message}`, context)
    else console[level](`${PREFIX} ${message}`)
    return
  }
  // 生产不留 info/warn，但 error 必须落一条：自定义 errorHandler 覆盖了 Vue 默认输出，
  // 若这里也静默，组件异常在本机就完全没有痕迹。
  if (level !== 'error') return
  const safe: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(context ?? {})) {
    if (PRODUCTION_KEYS.has(key)) safe[key] = value
  }
  if (Object.keys(safe).length) console.error(`${PREFIX} ${message}`, safe)
  else console.error(`${PREFIX} ${message}`)
}

export const logger = {
  debug(message: string, context?: Record<string, unknown>): void {
    emit('debug', message, context)
  },
  info(message: string, context?: Record<string, unknown>): void {
    emit('info', message, context)
  },
  warn(message: string, context?: Record<string, unknown>): void {
    emit('warn', message, context)
  },
  error(message: string, context?: Record<string, unknown>): void {
    emit('error', message, context)
  },
}
