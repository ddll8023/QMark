/** 轻提示队列：承载操作回执与可撤销提示，同时最多三条，定时器随条目一起清理。 */
import { reactive } from 'vue'

const MAX_TOASTS = 3
const DEFAULT_DURATION = 5000
const timers = new Map<number, ReturnType<typeof setTimeout>>()
let seq = 0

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
    }
  }
  if (duration > 0) {
    timers.set(id, setTimeout(() => removeToast(id), duration))
  }
  return id
}

export function removeToast(id: number): void {
  clearTimeout(timers.get(id))
  timers.delete(id)
  const index = toasts.findIndex((item) => item.id === id)
  if (index >= 0) toasts.splice(index, 1)
}

/** 悬停时暂停倒计时，避免用户来不及点撤销。 */
export function pauseToast(id: number): void {
  clearTimeout(timers.get(id))
  timers.delete(id)
}

/** 移出后按条目自身时长重新计时。 */
export function resumeToast(id: number): void {
  const toast = toasts.find((item) => item.id === id)
  if (!toast || toast.duration <= 0) return
  clearTimeout(timers.get(id))
  timers.set(id, setTimeout(() => removeToast(id), toast.duration))
}

/** 执行提示上的操作按钮并立即收起该提示。 */
export function runToastAction(toast: ToastItem): void {
  removeToast(toast.id)
  if (toast.onAction) toast.onAction()
}
