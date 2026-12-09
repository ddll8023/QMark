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
