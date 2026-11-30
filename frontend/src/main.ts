/** 应用入口：挂载 Vue 根组件并引入全局样式。 */
import { createApp } from 'vue'
import App from './App.vue'
import './styles/tokens.css'
import 'katex/dist/katex.min.css'

createApp(App).mount('#app')
