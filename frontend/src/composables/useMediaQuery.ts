/** 响应式媒体查询：返回当前是否命中，并在视口跨过断点时更新；用于书库窄屏抽屉与默认视图。 */
import { onBeforeUnmount, onMounted, ref, type Ref } from 'vue'

export function useMediaQuery(query: string): Ref<boolean> {
  const mql = window.matchMedia(query)
  const matches = ref(mql.matches)
  const onChange = (event: MediaQueryListEvent): void => {
    matches.value = event.matches
  }
  onMounted(() => {
    matches.value = mql.matches
    mql.addEventListener('change', onChange)
  })
  onBeforeUnmount(() => {
    mql.removeEventListener('change', onChange)
  })
  return matches
}
