<!-- 轻提示：替代原生 title，hover 与键盘聚焦双触发，延时出现避免扫过时连闪。
     用 fixed 定位，避免被目录栏、抽屉等 overflow 容器裁剪。 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    /** 提示文案；为空时不展示 */
    text?: string
    /** 相对触发元素的位置 */
    placement?: 'top' | 'bottom'
    /** 不展示（例如文案与当前状态无关时） */
    disabled?: boolean
    /** 延时，毫秒；键盘聚焦立即出现 */
    delay?: number
  }>(),
  { text: '', placement: 'top', disabled: false, delay: 300 },
)

const hostEl = ref<HTMLElement | null>(null)
const tipEl = ref<HTMLElement | null>(null)
const visible = ref(false)
const position = ref({ left: 0, top: 0 })
let timer: ReturnType<typeof setTimeout> | null = null

function clearTimer(): void {
  if (timer !== null) {
    clearTimeout(timer)
    timer = null
  }
}

function place(): void {
  const rect = hostEl.value?.getBoundingClientRect()
  if (!rect) return
  position.value = {
    left: rect.left + rect.width / 2,
    top: props.placement === 'top' ? rect.top - 6 : rect.bottom + 6,
  }
  // 夹取到视口内，避免贴近左右边缘的按钮提示被裁掉半截。
  nextTick(() => {
    const tip = tipEl.value
    if (!tip) return
    const width = tip.offsetWidth
    const half = width / 2
    const min = half + 8
    const max = Math.max(min, window.innerWidth - half - 8)
    position.value.left = Math.min(Math.max(position.value.left, min), max)
  })
}

function show(immediate = false): void {
  if (props.disabled || !props.text) return
  clearTimer()
  if (immediate) {
    place()
    visible.value = true
    return
  }
  timer = setTimeout(() => {
    place()
    visible.value = true
  }, props.delay)
}

function hide(): void {
  clearTimer()
  visible.value = false
}

/** 位置在显示时算一次，视口变化后必然错位，直接收起比跟随重算更稳。 */
function onViewportChange(): void {
  if (visible.value) hide()
}

onMounted(() => {
  window.addEventListener('scroll', onViewportChange, true)
  window.addEventListener('resize', onViewportChange)
})

onBeforeUnmount(() => {
  clearTimer()
  window.removeEventListener('scroll', onViewportChange, true)
  window.removeEventListener('resize', onViewportChange)
})
</script>

<template>
  <span
    ref="hostEl"
    class="qm-tip-host"
    @mouseenter="show()"
    @mouseleave="hide"
    @focusin="show(true)"
    @focusout="hide"
  >
    <slot />
    <span
      v-if="visible"
      ref="tipEl"
      class="qm-tip"
      :class="placement"
      role="tooltip"
      :style="{ left: `${position.left}px`, top: `${position.top}px` }"
    >{{ text }}</span>
  </span>
</template>
