/** 登录态：由 App.vue 持有一份，AuthView 通过 props 与事件接入，不做全局单例。 */
import { onUnmounted, ref } from 'vue'
import { fetchAuthStatus, loginAccount, logoutAccount, setupAccount } from '../api/auth'
import { messageOf } from '../api/client'
import type { AuthStatus } from '../api/types'

export type AuthState = 'loading' | 'setup' | 'login' | 'authed'

export function useAuth() {
  const state = ref<AuthState>('loading')
  const username = ref('')
  const submitting = ref(false)
  const error = ref('')

  /** 未初始化进设置页，已初始化但无有效会话进登录页。 */
  function applyStatus(status: AuthStatus): void {
    if (!status.initialized) {
      state.value = 'setup'
      username.value = ''
      return
    }
    state.value = status.username ? 'authed' : 'login'
    username.value = status.username ?? ''
  }

  /** 启动时探查服务端状态；不可达时停在登录页并显示原因，按钮即重试入口。 */
  async function bootstrap(): Promise<void> {
    try {
      applyStatus(await fetchAuthStatus())
    } catch (cause) {
      state.value = 'login'
      error.value = messageOf(cause, '无法连接服务')
    }
  }

  /** 按当前形态走初始化或登录，成功返回 true。 */
  async function submit(name: string, password: string): Promise<boolean> {
    if (submitting.value) return false
    error.value = ''
    submitting.value = true
    try {
      const status =
        state.value === 'setup'
          ? await setupAccount(name, password)
          : await loginAccount(name, password)
      applyStatus(status)
      return true
    } catch (cause) {
      error.value = messageOf(cause, '操作失败')
      return false
    } finally {
      submitting.value = false
    }
  }

  /** 注销会话；请求失败也回落登录页，因为 Cookie 可能已经失效。 */
  async function signOut(): Promise<void> {
    try {
      await logoutAccount()
    } catch {
      /* 忽略：本地状态已足以回到登录页 */
    }
    state.value = 'login'
    username.value = ''
    error.value = ''
  }

  /** 任意请求收到 401 后统一回落登录页，避免各调用点各自处理。 */
  function handleUnauthorized(): void {
    if (state.value !== 'authed') return
    state.value = 'login'
    username.value = ''
    error.value = '登录状态已失效，请重新登录'
  }

  window.addEventListener('qmark:unauthorized', handleUnauthorized)
  onUnmounted(() => window.removeEventListener('qmark:unauthorized', handleUnauthorized))

  return { state, username, submitting, error, bootstrap, submit, signOut }
}
