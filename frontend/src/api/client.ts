/** 请求客户端：统一解包响应壳并把传输/业务错误映射为可诊断的 AppError。 */
import type { ApiEnvelope } from './types'

/** 失败语义分类，调用方据此判断是否可静默处理（如 cancelled）。 */
export type AppErrorKind =
  | 'unknown'
  | 'network'
  | 'cancelled'
  | 'business'
  | 'validation'
  | 'unauthorized'
  | 'forbidden'
  | 'server'

export interface AppErrorOptions {
  kind?: AppErrorKind
  code?: number
  status?: number
}

export class AppError extends Error {
  readonly kind: AppErrorKind
  readonly code?: number
  readonly status?: number

  constructor(message: string, { kind = 'unknown', code, status }: AppErrorOptions = {}) {
    super(message)
    this.name = 'AppError'
    this.kind = kind
    this.code = code
    this.status = status
  }
}

/** 判断异常是否为本模块抛出的业务错误。 */
export function isAppError(error: unknown): error is AppError {
  return error instanceof AppError
}

/** 取异常的可读文案，非 Error 时回落到调用方给的默认值。 */
export function messageOf(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback
}

const BASE_URL = '/api'

/** 登录态失效时广播，供根组件统一回落到登录页，避免每个调用点各自处理。 */
function notifyUnauthorized(): void {
  window.dispatchEvent(new CustomEvent('qmark:unauthorized'))
}

function mapHttpError(status: number, body?: ApiEnvelope<unknown>): AppError {
  if (status === 401) {
    notifyUnauthorized()
    return new AppError('登录状态已失效', { kind: 'unauthorized', status })
  }
  if (status === 403) return new AppError('没有访问权限', { kind: 'forbidden', status })
  if (status === 422) return new AppError(body?.message || '请求参数校验失败', { kind: 'validation', status })
  if (status >= 500) return new AppError('服务暂时不可用', { kind: 'server', status })
  return new AppError(body?.message || '请求失败', { kind: 'business', status })
}

/** 请求被 AbortController 取消时抛 cancelled，避免与真实网络故障混淆。 */
function transportError(error: unknown): AppError {
  if (error instanceof Error && error.name === 'AbortError') {
    return new AppError('请求已取消', { kind: 'cancelled' })
  }
  return new AppError('网络连接失败', { kind: 'network' })
}

/** 发送 JSON POST 请求，返回响应壳中的 data。 */
export async function post<T>(
  path: string,
  body: unknown = {},
  { signal }: { signal?: AbortSignal } = {},
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal,
    })
  } catch (error) {
    throw transportError(error)
  }

  let result: ApiEnvelope<T>
  try {
    result = (await response.json()) as ApiEnvelope<T>
  } catch {
    throw mapHttpError(response.status)
  }

  if (!response.ok) {
    throw mapHttpError(response.status, result)
  }
  if (result?.code !== 0) {
    throw new AppError(result?.message || '操作失败', {
      kind: 'business',
      code: result?.code,
      status: response.status,
    })
  }
  return result.data
}

/** 上传 multipart 表单，返回响应壳中的 data。 */
export async function postForm<T>(
  path: string,
  formData: FormData,
  { signal }: { signal?: AbortSignal } = {},
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${BASE_URL}${path}`, { method: 'POST', body: formData, signal })
  } catch (error) {
    throw transportError(error)
  }

  let result: ApiEnvelope<T>
  try {
    result = (await response.json()) as ApiEnvelope<T>
  } catch {
    throw mapHttpError(response.status)
  }

  if (!response.ok) throw mapHttpError(response.status, result)
  if (result?.code !== 0) {
    throw new AppError(result?.message || '导入失败', {
      kind: 'business',
      code: result?.code,
      status: response.status,
    })
  }
  return result.data
}
