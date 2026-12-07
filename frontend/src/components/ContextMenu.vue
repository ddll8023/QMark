<!-- 上下文菜单：由行尾「⋯」或右键触发，按指针坐标定位，溢出视口时翻转；点击外部、Esc、滚动或缩放关闭。 -->
<script lang="ts">
/** 菜单项：分隔符与可执行项互斥，避免用布尔字段同时表达两种形态。 */
export type ContextMenuItem =
  | { key: string; label: string; danger?: boolean; separator?: never }
  | { separator: true; key?: never; label?: never; danger?: never }
</script>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    open?: boolean
    x?: number
    y?: number
    items?: ContextMenuItem[]
  }>(),
  { open: false, x: 0, y: 0, items: () => [] },
)

const emit = defineEmits<{
  select: [key: string]
  close: []
}>()

const menuRef = ref<HTMLElement | null>(null)
const position = ref({ left: props.x, top: props.y })

/** 定位后测量尺寸，右侧或下方空间不足时贴边翻转。 */
async function place(): Promise<void> {
  await nextTick()
  const element = menuRef.value
  if (!element) return
  const { width, height } = element.getBoundingClientRect()
  const margin = 8
  const maxLeft = Math.max(margin, window.innerWidth - width - margin)
  const maxTop = Math.max(margin, window.innerHeight - height - margin)
  const rawLeft = props.x + width + margin > window.innerWidth ? props.x - width : props.x
  const rawTop = props.y + height + margin > window.innerHeight ? props.y - height : props.y
  position.value = {
    left: Math.min(maxLeft, Math.max(margin, rawLeft)),
    top: Math.min(maxTop, Math.max(margin, rawTop)),
  }
  element.querySelector<HTMLElement>('[role="menuitem"]')?.focus()
}

function onPointerDown(event: MouseEvent): void {
  if (menuRef.value?.contains(event.target as Node)) return
  emit('close')
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    emit('close')
    return
  }
  if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
  const buttons = [...(menuRef.value?.querySelectorAll<HTMLElement>('[role="menuitem"]') || [])]
  if (!buttons.length) return
  event.preventDefault()
  const active = document.activeElement
  const index = active instanceof HTMLElement ? buttons.indexOf(active) : -1
  const step = event.key === 'ArrowDown' ? 1 : -1
  buttons[(index + step + buttons.length) % buttons.length]?.focus()
}

function onScroll(): void {
  emit('close')
}

function cleanup(): void {
  window.removeEventListener('pointerdown', onPointerDown, true)
  window.removeEventListener('keydown', onKeydown, true)
  window.removeEventListener('scroll', onScroll, true)
  window.removeEventListener('resize', onScroll)
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      place()
      window.addEventListener('pointerdown', onPointerDown, true)
      window.addEventListener('keydown', onKeydown, true)
      window.addEventListener('scroll', onScroll, true)
      window.addEventListener('resize', onScroll)
    } else {
      cleanup()
    }
  },
)

onBeforeUnmount(cleanup)
</script>

<template>
  <Teleport to="body">
    <div
      v-if="props.open"
      ref="menuRef"
      class="qm-menu qm-menu-ctx"
      role="menu"
      :style="{ left: `${position.left}px`, top: `${position.top}px` }"
      @contextmenu.prevent
    >
      <template v-for="(item, index) in props.items" :key="index">
        <div v-if="item.separator" class="qm-menu-sep" role="separator"></div>
        <button
          v-else
          type="button"
          role="menuitem"
          class="qm-menu-item"
          :class="{ 'is-danger': item.danger }"
          @click="emit('select', item.key)"
        >{{ item.label }}</button>
      </template>
    </div>
  </Teleport>
</template>
