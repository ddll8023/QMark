/** 全局确认对话框状态：以 Promise 返回用户选择，应用顶层挂载一次即可随处调用。 */
import { reactive } from 'vue'

export interface ConfirmState {
  open: boolean
  title: string
  description: string
  detail: string
  confirmLabel: string
  danger: boolean
}

export interface RequestConfirmOptions {
  title: string
  description?: string
  detail?: string
  confirmLabel?: string
  danger?: boolean
}

export const confirmState = reactive<ConfirmState>({
  open: false,
  title: '',
  description: '',
  detail: '',
  confirmLabel: '确认',
  danger: false,
})

let settle: ((value: boolean) => void) | null = null

/** 打开确认框，确认返回 true，取消或关闭返回 false。 */
export function requestConfirm({
  title,
  description = '',
  detail = '',
  confirmLabel = '确认',
  danger = false,
}: RequestConfirmOptions): Promise<boolean> {
  return new Promise<boolean>((resolve) => {
    // 上一个未结算的请求按取消处理，避免 Promise 悬挂。
    if (settle) settle(false)
    settle = resolve
    Object.assign(confirmState, { open: true, title, description, detail, confirmLabel, danger })
  })
}

/** 结算当前确认请求；组件在确认、取消、Esc 与遮罩点击时调用。 */
export function resolveConfirm(value: boolean): void {
  confirmState.open = false
  const fn = settle
  settle = null
  if (fn) fn(value)
}
