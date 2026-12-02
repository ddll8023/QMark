<!-- 下拉选择：替代原生 select，触发器与 .qm-input 同观感，选项列表以 listbox 浮层承载。
     菜单 Teleport 到 body 并用 fixed 定位——弹窗正文是滚动容器，菜单留在原地会被 overflow 裁掉。 -->
<script setup lang="ts" generic="T extends string | number | null">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue?: T
    options: { value: T; label: string }[]
    placeholder?: string
    disabled?: boolean
    ariaLabel?: string
  }>(),
  { placeholder: '请选择', disabled: false, ariaLabel: '' },
)

const emit = defineEmits<{ 'update:modelValue': [value: T] }>()

/** 菜单层级：高于弹窗遮罩（100），低于确认框（110）。 */
const MENU_Z = 105
/** 菜单最大高与项高取自 form/select.md：232px 上限、项高不低于 32px。 */
const MENU_MAX_HEIGHT = 232
const OPTION_HEIGHT = 32
const GAP = 6
const EDGE = 8

const open = ref(false)
const active = ref(0)
const triggerRef = ref<HTMLButtonElement | null>(null)
const menuRef = ref<HTMLUListElement | null>(null)
const position = ref({ left: 0, top: 0, width: 0, up: false })

const selectedIndex = computed(() =>
  props.options.findIndex((item) => item.value === props.modelValue),
)
const selected = computed<{ value: T; label: string } | null>(() =>
  selectedIndex.value >= 0 ? props.options[selectedIndex.value] : null,
)

const menuStyle = computed(() => {
  const box = position.value
  return {
    left: `${box.left}px`,
    top: `${box.top}px`,
    width: `${box.width}px`,
    maxHeight: `${MENU_MAX_HEIGHT}px`,
    zIndex: MENU_Z,
    // 向上展开用自身高度回退，避免先渲染再测量造成跳动。
    transform: box.up ? 'translateY(-100%)' : 'none',
  }
})

/** 按触发器位置定位；下方放不下且上方更宽裕时向上展开。 */
function measure(): void {
  const trigger = triggerRef.value
  if (!trigger) return
  const rect = trigger.getBoundingClientRect()
  const contentHeight = Math.min(MENU_MAX_HEIGHT, props.options.length * OPTION_HEIGHT + 10)
  const below = window.innerHeight - rect.bottom - GAP - EDGE
  const above = rect.top - GAP - EDGE
  const up = below < contentHeight && above > below
  position.value = {
    left: Math.min(Math.max(EDGE, rect.left), Math.max(EDGE, window.innerWidth - rect.width - EDGE)),
    top: up ? rect.top - GAP : rect.bottom + GAP,
    width: rect.width,
    up,
  }
}

function focusOption(index: number): void {
  if (!props.options.length) return
  active.value = (index + props.options.length) % props.options.length
  const items = menuRef.value?.querySelectorAll<HTMLElement>('[role="option"]')
  items?.[active.value]?.focus()
}

async function openMenu(startIndex?: number): Promise<void> {
  if (props.disabled || !props.options.length) return
  measure()
  open.value = true
  active.value = startIndex ?? (selectedIndex.value >= 0 ? selectedIndex.value : 0)
  await nextTick()
  focusOption(active.value)
}

function closeMenu(restoreFocus: boolean): void {
  if (!open.value) return
  open.value = false
  if (restoreFocus) triggerRef.value?.focus()
}

function toggle(): void {
  if (open.value) closeMenu(true)
  else void openMenu()
}

function pick(index: number): void {
  const option = props.options[index]
  if (!option) return
  emit('update:modelValue', option.value)
  closeMenu(true)
}

function onTriggerKey(event: KeyboardEvent): void {
  // 展开后焦点已移交选项，键位由菜单统一处理。
  if (open.value || props.disabled) return
  if (event.key === 'Enter' || event.key === ' ' || event.key === 'ArrowDown') {
    event.preventDefault()
    void openMenu()
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    void openMenu(props.options.length - 1)
  }
}

function onMenuKey(event: KeyboardEvent): void {
  if (event.key === 'Tab') {
    closeMenu(false)
    return
  }
  const actions: Record<string, () => void> = {
    ArrowDown: () => focusOption(active.value + 1),
    ArrowUp: () => focusOption(active.value - 1),
    Home: () => focusOption(0),
    End: () => focusOption(props.options.length - 1),
    Enter: () => pick(active.value),
    ' ': () => pick(active.value),
    Escape: () => closeMenu(true),
  }
  const action = actions[event.key]
  if (!action) return
  event.preventDefault()
  action()
}

function onPointerDown(event: PointerEvent): void {
  if (!open.value) return
  const target = event.target as Node
  if (triggerRef.value?.contains(target) || menuRef.value?.contains(target)) return
  closeMenu(false)
}

function onViewportChange(): void {
  if (open.value) measure()
}

watch(
  () => props.disabled,
  (disabled) => {
    if (disabled) closeMenu(false)
  },
)

onMounted(() => {
  document.addEventListener('pointerdown', onPointerDown)
  // capture 阶段接滚动：弹窗正文滚动不会冒泡到 window。
  window.addEventListener('scroll', onViewportChange, true)
  window.addEventListener('resize', onViewportChange)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onPointerDown)
  window.removeEventListener('scroll', onViewportChange, true)
  window.removeEventListener('resize', onViewportChange)
})

/** 供父级弹窗打开时聚焦，语义与原生控件一致。 */
defineExpose({ focus: () => triggerRef.value?.focus() })
</script>

<template>
  <div class="qm-select">
    <button
      ref="triggerRef"
      type="button"
      class="qm-select-trigger"
      :class="{ open, 'is-empty': !selected }"
      :disabled="disabled"
      :aria-label="ariaLabel || undefined"
      aria-haspopup="listbox"
      :aria-expanded="open"
      @click="toggle"
      @keydown="onTriggerKey"
    >
      <span class="qm-select-value">{{ selected?.label ?? placeholder }}</span>
      <svg class="qm-select-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="m6 9 6 6 6-6" />
      </svg>
    </button>
    <Teleport to="body">
      <ul
        v-if="open"
        ref="menuRef"
        class="qm-select-menu"
        role="listbox"
        tabindex="-1"
        :style="menuStyle"
        @keydown="onMenuKey"
      >
        <li
          v-for="(item, index) in options"
          :key="String(item.value)"
          role="option"
          tabindex="-1"
          class="qm-select-option"
          :class="{ active: index === active }"
          :aria-selected="item.value === modelValue"
          @mouseenter="active = index"
          @click="pick(index)"
        >
          <span class="qm-select-option-label">{{ item.label }}</span>
          <svg v-if="item.value === modelValue" class="qm-select-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="m5 12 5 5L19 7" />
          </svg>
        </li>
      </ul>
    </Teleport>
  </div>
</template>
