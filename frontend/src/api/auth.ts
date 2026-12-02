/** 鉴权端点封装：单账号模式，状态查询决定前端进入设置页还是登录页。 */
import { post } from './client'
import type { AuthStatus } from './types'

/** 查询初始化状态与当前登录账号；未登录时 username 为 null。 */
export function fetchAuthStatus(): Promise<AuthStatus> {
  return post<AuthStatus>('/auth/status')
}

/** 首次设置账号，成功后后端直接下发会话 Cookie。 */
export function setupAccount(username: string, password: string): Promise<AuthStatus> {
  return post<AuthStatus>('/auth/setup', { username, password })
}

/** 账号密码登录，成功后后端下发会话 Cookie。 */
export function loginAccount(username: string, password: string): Promise<AuthStatus> {
  return post<AuthStatus>('/auth/login', { username, password })
}

/** 注销当前会话；未登录时调用同样成功。 */
export function logoutAccount(): Promise<void> {
  return post<void>('/auth/logout')
}
