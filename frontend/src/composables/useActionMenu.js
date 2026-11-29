/** 行内菜单状态：记录锚点元素、菜单项与业务上下文，供 ActionMenu 组件定位渲染。 */
import { ref, shallowRef } from 'vue'

export function useActionMenu() {
  const open = ref(false)
  const anchor = shallowRef(null)
  const items = ref([])
  const context = ref(null)

  /** 同一个锚点重复点击时收起，换锚点则直接切换内容。 */
  function toggle(event, nextItems, nextContext = null) {
    const element = event.currentTarget
    if (open.value && anchor.value === element) {
      close()
      return
    }
    anchor.value = element
    items.value = nextItems
    context.value = nextContext
    open.value = true
  }

  function close() {
    open.value = false
  }

  return { open, anchor, items, context, toggle, close }
}
