<!-- 上下文菜单：由行尾「⋯」或右键触发，按指针坐标定位，溢出视口时翻转；点击外部、Esc、外部滚动或缩放关闭，菜单自身内部滚动不关闭。
     单选类菜单（如排序）在项上带 checked，整组随之改用 menuitemradio 语义并渲染勾位。 -->
<script lang="ts">
/** 菜单项：分隔符与可执行项互斥，避免用布尔字段同时表达两种形态；checked 只表达「当前生效项」。 */
export type ContextMenuItem =
  | { key: string; label: string; danger?: boolean; checked?: boolean; separator?: never }
  | { separator: true; key?: never; label?: never; danger?: never; checked?: never }
</script>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'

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

/** 有任一项声明 checked 即整组按单选菜单渲染：未选中项也保留勾位，标题才对齐。 */
const hasCheck = computed<boolean>(() =>
  props.items.some((item) => !item.separator && item.checked !== undefined),
)

/** 可聚焦项：单选菜单用 menuitemradio，其余仍是 menuitem，两处查询都要覆盖。 */
const ITEM_SELECTOR = '[role="menuitem"], [role="menuitemradio"]'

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
  element.querySelector<HTMLElement>(ITEM_SELECTOR)?.focus()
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
  if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return
  const buttons = [...(menuRef.value?.querySelectorAll<HTMLElement>(ITEM_SELECTOR) || [])]
  if (!buttons.length) return
  event.preventDefault()
  if (event.key === 'Home') {
    buttons[0]?.focus()
    return
  }
  if (event.key === 'End') {
    buttons[buttons.length - 1]?.focus()
    return
  }
  const active = document.activeElement
  const index = active instanceof HTMLElement ? buttons.indexOf(active) : -1
  const step = event.key === 'ArrowDown' ? 1 : -1
  buttons[(index + step + buttons.length) % buttons.length]?.focus()
}

function onScroll(event: Event): void {
  // 长菜单自身内部滚动不应触发关闭，只响应外部滚动
  const target = event.target
  if (menuRef.value && target instanceof Node && menuRef.value.contains(target)) return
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
          :role="hasCheck ? 'menuitemradio' : 'menuitem'"
          :aria-checked="hasCheck ? item.checked === true : undefined"
          class="qm-menu-item"
          :class="{ 'is-danger': item.danger }"
          @click="emit('select', item.key)"
        >
          <span class="qm-menu-label">{{ item.label }}</span>
          <span v-if="hasCheck" class="qm-menu-check" :class="{ 'is-on': item.checked }" aria-hidden="true">✓</span>
        </button>
      </template>
    </div>
  </Teleport>
</template>
