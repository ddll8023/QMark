/** 应用入口：挂载 Vue 根组件、引入全局样式，并把渲染期异常接到统一日志出口。 */
import { createApp } from 'vue'
import App from './App.vue'
import './styles/tokens.css'
import 'katex/dist/katex.min.css'
import { logger } from './utils/logger'

const app = createApp(App)

// 组件内未捕获的异常默认只进控制台且缺少组件线索，这里补上生命周期钩子信息。
// 异常文案进首参，生产环境仍可见；堆栈与钩子名只留在开发上下文里。
app.config.errorHandler = (error, _instance, info) => {
  const detail = error instanceof Error ? error.message : String(error)
  logger.error(`组件渲染异常：${detail}`, {
    info,
    stack: error instanceof Error ? error.stack : undefined,
  })
}

app.mount('#app')

/**
 * 代码复制走一次全局委托：代码卡片由 Markdown 渲染器直出在 v-html 里，
 * 逐处绑定事件必漏，且卡片结构变了就要跟着改。
 */
document.addEventListener('click', (event) => {
  const target = event.target as HTMLElement | null
  const button = target?.closest<HTMLButtonElement>('.qm-code-copy')
  if (!button) return
  const code = button.closest('.qm-code-card')?.querySelector('code')
  if (!code) return
  navigator.clipboard?.writeText(code.textContent ?? '').catch(() => undefined)
  button.textContent = '已复制'
  window.setTimeout(() => {
    button.textContent = '复制'
  }, 1400)
})
