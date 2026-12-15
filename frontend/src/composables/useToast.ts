/** 轻提示队列：承载操作回执与可撤销提示，同时最多三条，定时器随条目一起清理。 */
import { reactive } from 'vue'

const MAX_TOASTS = 3
const DEFAULT_DURATION = 5000
const timers = new Map<number, ReturnType<typeof setTimeout>>()
/** 暂停时记录的剩余毫秒与本次计时起点：resume 只续剩余时间，不重新续满。 */
const remaining = new Map<number, number>()
const startedAt = new Map<number, number>()
let seq = 0

function schedule(id: number, ms: number): void {
  startedAt.set(id, Date.now())
  timers.set(id, setTimeout(() => removeToast(id), ms))
}

export interface ToastItem {
  id: number
  message: string
  actionLabel: string
  onAction: (() => void) | null
  duration: number
}

export interface PushToastOptions {
  message: string
  actionLabel?: string
  onAction?: (() => void) | null
  duration?: number
}

export const toasts = reactive<ToastItem[]>([])

/** 追加一条提示；duration 为 0 时不自动消失，用于需要用户处置的提示。 */
export function pushToast({
  message,
  actionLabel = '',
  onAction = null,
  duration = DEFAULT_DURATION,
}: PushToastOptions): number {
  const id = ++seq
  toasts.push({ id, message, actionLabel, onAction, duration })
  if (toasts.length > MAX_TOASTS) {
    const dropped = toasts.shift()
    if (dropped) {
      clearTimeout(timers.get(dropped.id))
      timers.delete(dropped.id)
      remaining.delete(dropped.id)
      startedAt.delete(dropped.id)
    }
  }
  if (duration > 0) {
    remaining.set(id, duration)
    schedule(id, duration)
  }
  return id
}

export function removeToast(id: number): void {
  clearTimeout(timers.get(id))
  timers.delete(id)
  remaining.delete(id)
  startedAt.delete(id)
  const index = toasts.findIndex((item) => item.id === id)
  if (index >= 0) toasts.splice(index, 1)
}

/** 悬停或键盘聚焦时暂停倒计时，记录已流逝时间以便续计剩余时长。 */
export function pauseToast(id: number): void {
  if (!timers.has(id)) return
  clearTimeout(timers.get(id))
  timers.delete(id)
  const left = Math.max(0, (remaining.get(id) ?? 0) - (Date.now() - (startedAt.get(id) ?? Date.now())))
  remaining.set(id, left)
  startedAt.delete(id)
}

/** 移出或失焦后按剩余时长继续计时，不把整段时长重新续满。 */
export function resumeToast(id: number): void {
  const toast = toasts.find((item) => item.id === id)
  const left = remaining.get(id)
  if (!toast || toast.duration <= 0 || left === undefined || left <= 0) return
  if (timers.has(id)) return
  schedule(id, left)
}

/** 执行提示上的操作按钮并立即收起该提示。 */
export function runToastAction(toast: ToastItem): void {
  removeToast(toast.id)
  if (toast.onAction) toast.onAction()
}
