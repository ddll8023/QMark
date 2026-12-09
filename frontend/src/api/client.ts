/** 请求客户端：统一解包响应壳，把传输/业务错误映射为可诊断的 AppError，并在失败时输出诊断日志。 */
import type { ApiEnvelope } from './types'
import { logger } from '../utils/logger'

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
  requestId?: string
}

export class AppError extends Error {
  readonly kind: AppErrorKind
  readonly code?: number
  readonly status?: number
  /** 后端 X-Request-Id；带它去日志里能直接定位同一次请求。 */
  readonly requestId?: string

  constructor(
    message: string,
    { kind = 'unknown', code, status, requestId }: AppErrorOptions = {},
  ) {
    super(message)
    this.name = 'AppError'
    this.kind = kind
    this.code = code
    this.status = status
    this.requestId = requestId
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

function mapHttpError(
  status: number,
  body?: ApiEnvelope<unknown>,
  requestId?: string,
): AppError {
  if (status === 401) {
    notifyUnauthorized()
    return new AppError('登录状态已失效', { kind: 'unauthorized', status, requestId })
  }
  if (status === 403) return new AppError('没有访问权限', { kind: 'forbidden', status, requestId })
  if (status === 422) {
    return new AppError(body?.message || '请求参数校验失败', {
      kind: 'validation',
      status,
      requestId,
    })
  }
  if (status >= 500) return new AppError('服务暂时不可用', { kind: 'server', status, requestId })
  return new AppError(body?.message || '请求失败', { kind: 'business', status, requestId })
}

/** 取后端回写的请求号；缺失时返回 undefined，不影响错误语义。 */
function requestIdOf(response: Response): string | undefined {
  return response.headers.get('X-Request-Id') ?? undefined
}

/** 失败统一记一条日志后原样抛出：调用点继续只处理 UI 反馈，不重复记录。 */
function reportFailure(path: string, error: AppError): AppError {
  const context = {
    kind: error.kind,
    status: error.status,
    requestId: error.requestId,
    message: error.message,
  }
  if (error.kind === 'cancelled') logger.debug(`${path} 请求已取消`, context)
  else logger.warn(`${path} 请求失败`, context)
  return error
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
    throw reportFailure(path, transportError(error))
  }

  const requestId = requestIdOf(response)
  let result: ApiEnvelope<T>
  try {
    result = (await response.json()) as ApiEnvelope<T>
  } catch {
    throw reportFailure(path, mapHttpError(response.status, undefined, requestId))
  }

  if (!response.ok) {
    throw reportFailure(path, mapHttpError(response.status, result, requestId))
  }
  if (result?.code !== 0) {
    throw reportFailure(
      path,
      new AppError(result?.message || '操作失败', {
        kind: 'business',
        code: result?.code,
        status: response.status,
        requestId,
      }),
    )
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
    throw reportFailure(path, transportError(error))
  }

  const requestId = requestIdOf(response)
  let result: ApiEnvelope<T>
  try {
    result = (await response.json()) as ApiEnvelope<T>
  } catch {
    throw reportFailure(path, mapHttpError(response.status, undefined, requestId))
  }

  if (!response.ok) throw reportFailure(path, mapHttpError(response.status, result, requestId))
  if (result?.code !== 0) {
    throw reportFailure(
      path,
      new AppError(result?.message || '导入失败', {
        kind: 'business',
        code: result?.code,
        status: response.status,
        requestId,
      }),
    )
  }
  return result.data
}
