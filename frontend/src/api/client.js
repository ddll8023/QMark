/** 请求客户端：统一解包响应壳并把传输/业务错误映射为可诊断的 AppError。 */

export class AppError extends Error {
  constructor(message, { kind = 'unknown', code = undefined, status = undefined } = {}) {
    super(message)
    this.name = 'AppError'
    this.kind = kind
    this.code = code
    this.status = status
  }
}

const BASE_URL = '/api'

function mapHttpError(status, body) {
  if (status === 401) return new AppError('登录状态已失效', { kind: 'unauthorized', status })
  if (status === 403) return new AppError('没有访问权限', { kind: 'forbidden', status })
  if (status === 422) return new AppError(body?.message || '请求参数校验失败', { kind: 'validation', status })
  if (status >= 500) return new AppError('服务暂时不可用', { kind: 'server', status })
  return new AppError(body?.message || '请求失败', { kind: 'business', status })
}

/** 发送 JSON POST 请求，返回响应壳中的 data。 */
export async function post(path, body = {}, { signal } = {}) {
  let response
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error?.name === 'AbortError') throw new AppError('请求已取消', { kind: 'cancelled' })
    throw new AppError('网络连接失败', { kind: 'network' })
  }

  let result
  try {
    result = await response.json()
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
export async function postForm(path, formData, { signal } = {}) {
  let response
  try {
    response = await fetch(`${BASE_URL}${path}`, { method: 'POST', body: formData, signal })
  } catch (error) {
    if (error?.name === 'AbortError') throw new AppError('请求已取消', { kind: 'cancelled' })
    throw new AppError('网络连接失败', { kind: 'network' })
  }

  let result
  try {
    result = await response.json()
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
