<!-- QmSegmented：统一实现单选分段与视图标签切换，负责 roving tabindex、方向键、选中指示块和主题样式。 -->
<script setup lang="ts" generic="T extends string | number">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import type { VNode } from 'vue'

interface SegmentedOption<TValue extends string | number> {
  value: TValue
  label: string
  disabled?: boolean
  /** tablist 面板关联；radio 选项不使用。 */
  id?: string
  controls?: string
}

const props = withDefaults(
  defineProps<{
    modelValue: T | null
    options: readonly SegmentedOption<T>[]
    label: string
    mode: 'radio' | 'tabs'
    id?: string
    density?: 'regular' | 'compact' | 'touch'
    shape?: 'fixed' | 'capsule'
    fullWidth?: boolean
    /** 放入 role="toolbar" 时方向键只移动焦点，Space 才提交当前选项。 */
    inToolbar?: boolean
    /** 多版本场景按内容宽度排布，外层可横向滚动。 */
    fit?: 'equal' | 'content'
  }>(),
  { density: 'regular', shape: 'fixed', fullWidth: false, inToolbar: false, fit: 'equal' },
)

const emit = defineEmits<{ 'update:modelValue': [value: T] }>()

defineSlots<{
  option?: (scope: { option: SegmentedOption<T>; selected: boolean }) => VNode[]
}>()

const rootRef = ref<HTMLDivElement | null>(null)
const buttonRefs = ref<(HTMLButtonElement | null)[]>([])
const thumbX = ref(0)
const thumbWidth = ref(0)
const focusedIndex = ref(-1)
const generatedId = useId()
let resizeObserver: ResizeObserver | null = null

const rootId = computed(() => props.id ?? `qm-segmented-${generatedId}`)
const selectedIndex = computed(() => props.options.findIndex((option) => option.value === props.modelValue))
const firstEnabledIndex = computed(() => props.options.findIndex((option) => !option.disabled))
const rovingIndex = computed(() => {
  const focused = props.options[focusedIndex.value]
  if (focused && !focused.disabled) return focusedIndex.value
  const selected = props.options[selectedIndex.value]
  if (selected && !selected.disabled) return selectedIndex.value
  return firstEnabledIndex.value
})

function optionId(option: SegmentedOption<T>, index: number): string {
  return option.id ?? `${rootId.value}-option-${index + 1}`
}

function setButtonRef(index: number, element: unknown): void {
  buttonRefs.value[index] = element instanceof HTMLButtonElement ? element : null
}

function measureThumb(): void {
  const root = rootRef.value
  const index = selectedIndex.value
  const button = buttonRefs.value[index]
  if (!root || !button || props.options[index]?.disabled) {
    thumbWidth.value = 0
    return
  }
  const rootRect = root.getBoundingClientRect()
  const buttonRect = button.getBoundingClientRect()
  const style = window.getComputedStyle(root)
  const inset = root.clientLeft + (Number.parseFloat(style.paddingLeft) || 0)
  // 宽度即时赋值，只让 translateX 过渡，避免指示块逐帧触发布局。
  thumbX.value = buttonRect.left - rootRect.left - inset + root.scrollLeft
  thumbWidth.value = buttonRect.width
}

function focusOption(index: number): void {
  const option = props.options[index]
  if (!option || option.disabled) return
  focusedIndex.value = index
  const value = option.value
  // emit 后父级可能重排选项；下一帧按值重新定位，避免索引指向另一项。
  void nextTick(() => {
    const currentIndex = props.options.findIndex((item) => item.value === value)
    if (currentIndex >= 0 && !props.options[currentIndex]?.disabled) {
      focusedIndex.value = currentIndex
      buttonRefs.value[currentIndex]?.focus()
    }
  })
}

function chooseOption(index: number): void {
  const option = props.options[index]
  if (!option || option.disabled) return
  focusedIndex.value = index
  emit('update:modelValue', option.value)
}

function onClick(index: number): void {
  chooseOption(index)
}

function onFocusIn(event: FocusEvent): void {
  const index = buttonRefs.value.findIndex((button) => button === event.target)
  if (index >= 0) focusedIndex.value = index
}

function onFocusOut(event: FocusEvent): void {
  if (!(event.relatedTarget instanceof Node) || !rootRef.value?.contains(event.relatedTarget)) {
    focusedIndex.value = -1
  }
}

function onKeydown(event: KeyboardEvent): void {
  const currentIndex = buttonRefs.value.findIndex((button) => button === event.target)
  const startIndex = currentIndex >= 0 ? currentIndex : rovingIndex.value
  const enabled = props.options
    .map((option, index) => ({ option, index }))
    .filter(({ option }) => !option.disabled)
    .map(({ index }) => index)
  if (!enabled.length) return

  let targetIndex: number | undefined
  const isVerticalArrow = event.key === 'ArrowDown' || event.key === 'ArrowUp'
  const isHorizontalArrow = event.key === 'ArrowRight' || event.key === 'ArrowLeft'
  if ((props.mode === 'radio' && (isVerticalArrow || isHorizontalArrow)) || (props.mode === 'tabs' && isHorizontalArrow)) {
    const currentPosition = enabled.indexOf(startIndex)
    const direction = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1 : -1
    targetIndex = enabled[(currentPosition + direction + enabled.length) % enabled.length]
  } else if (event.key === 'Home') {
    targetIndex = enabled[0]
  } else if (event.key === 'End') {
    targetIndex = enabled[enabled.length - 1]
  } else if (event.key === ' ' && props.inToolbar) {
    event.preventDefault()
    if (startIndex >= 0) chooseOption(startIndex)
    return
  } else {
    return
  }

  event.preventDefault()
  if (targetIndex === undefined) return
  if (props.inToolbar) focusOption(targetIndex)
  else {
    chooseOption(targetIndex)
    focusOption(targetIndex)
  }
}

function observeButtons(): void {
  if (!resizeObserver) return
  for (const button of buttonRefs.value) {
    if (button) resizeObserver.observe(button)
  }
}

/** 移除旧值对应的按钮引用，避免重排后 ref 数组残留导致测量取错元素。 */
function trimButtonRefs(count: number): void {
  if (buttonRefs.value.length > count) buttonRefs.value.length = count
}

/** 选项增减后会渲染新按钮，重新挂上观察并测量，防止内容宽度档指示块位置过期。 */
watch(
  () => props.options.map((option) => option.value).join('|'),
  () => {
    trimButtonRefs(props.options.length)
    void nextTick(() => { observeButtons(); measureThumb() })
  },
)
watch(() => props.modelValue, () => void nextTick(measureThumb))
watch(() => props.density, () => void nextTick(measureThumb))

onMounted(() => {
  void nextTick(measureThumb)
  if (typeof ResizeObserver !== 'undefined' && rootRef.value) {
    resizeObserver = new ResizeObserver(measureThumb)
    resizeObserver.observe(rootRef.value)
    trimButtonRefs(props.options.length)
    observeButtons()
  }
  window.addEventListener('resize', measureThumb)
  if (document.fonts?.ready) void document.fonts.ready.then(measureThumb)
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  window.removeEventListener('resize', measureThumb)
})
</script>

<template>
  <div
    :id="rootId"
    ref="rootRef"
    class="qm-seg"
    :class="[
      `is-${density}`,
      { 'is-capsule': shape === 'capsule', 'is-full-width': fullWidth, 'is-content-fit': fit === 'content', 'is-scrollable': fit === 'content' },
    ]"
    :role="mode === 'tabs' ? 'tablist' : 'radiogroup'"
    :aria-label="label"
    :aria-orientation="mode === 'tabs' ? 'horizontal' : undefined"
    @focusin="onFocusIn"
    @focusout="onFocusOut"
    @keydown="onKeydown"
  >
    <span
      class="qm-seg-thumb"
      aria-hidden="true"
      :style="{ width: `${thumbWidth}px`, transform: `translateX(${thumbX}px)`, opacity: thumbWidth ? 1 : 0 }"
    />
    <button
      v-for="(option, index) in options"
      :key="`${typeof option.value}:${String(option.value)}`"
      :ref="(element) => setButtonRef(index, element)"
      type="button"
      class="qm-seg-item"
      :class="{ active: option.value === modelValue }"
      :id="mode === 'tabs' ? optionId(option, index) : undefined"
      :role="mode === 'tabs' ? 'tab' : 'radio'"
      :aria-selected="mode === 'tabs' ? option.value === modelValue : undefined"
      :aria-checked="mode === 'radio' ? option.value === modelValue : undefined"
      :aria-controls="mode === 'tabs' ? option.controls : undefined"
      :tabindex="index === rovingIndex && !option.disabled ? 0 : -1"
      :disabled="option.disabled"
      @click="onClick(index)"
    >
      <slot name="option" :option="option" :selected="option.value === modelValue">{{ option.label }}</slot>
    </button>
  </div>
</template>

<style scoped>
.qm-seg {
  position: relative;
  isolation: isolate;
  display: inline-flex;
  align-items: center;
  gap: 0;
  padding: 2px;
  border-radius: var(--radius);
  background: var(--chip);
}

.qm-seg.is-full-width {
  width: 100%;
}

.qm-seg.is-capsule,
.qm-seg.is-capsule .qm-seg-thumb,
.qm-seg.is-capsule .qm-seg-item {
  border-radius: var(--radius-pill);
}

.qm-seg.is-scrollable {
  max-width: 100%;
  overflow-x: auto;
  scrollbar-width: none;
}

.qm-seg.is-scrollable::-webkit-scrollbar {
  display: none;
}

.qm-seg-thumb {
  position: absolute;
  z-index: 0;
  top: 2px;
  bottom: 2px;
  left: 2px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  box-shadow: var(--shadow-thumb);
  pointer-events: none;
  transition: transform 180ms cubic-bezier(0.32, 0.72, 0, 1);
}

.qm-seg-item {
  position: relative;
  z-index: 1;
  flex: 1 1 0;
  min-width: 0;
  min-height: 28px;
  padding: 0 13px;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-2);
  font-family: inherit;
  font-size: 12.5px;
  white-space: nowrap;
  cursor: pointer;
  transition: color 140ms var(--ease);
}

.qm-seg.is-compact .qm-seg-item {
  min-height: 24px;
  padding-inline: 10px;
  font-size: 12px;
}

.qm-seg.is-touch .qm-seg-item {
  min-height: 36px;
  padding-inline: 10px;
}

.qm-seg.is-content-fit .qm-seg-item {
  flex: 0 0 auto;
}

.qm-seg-item:hover:not(.active):not(:disabled) {
  color: var(--text);
}

.qm-seg-item.active {
  color: var(--text);
  font-weight: 600;
}

.qm-seg-item:focus-visible {
  z-index: 2;
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.qm-seg-item:disabled {
  cursor: not-allowed;
  opacity: 0.42;
}

@media (pointer: coarse) {
  .qm-seg-item {
    min-width: 44px;
  }

  .qm-seg.is-regular .qm-seg-item::after {
    position: absolute;
    inset: -8px 0;
    content: "";
  }

  .qm-seg.is-compact .qm-seg-item::after {
    position: absolute;
    inset: -10px 0;
    content: "";
  }

  .qm-seg.is-touch .qm-seg-item::after {
    position: absolute;
    inset: -4px 0;
    content: "";
  }
}

@media (max-width: 767px) {
  .qm-seg.is-compact .qm-seg-item::after {
    inset-block: -6px;
  }

  .qm-seg.is-compact .qm-seg-item {
    min-height: 32px;
    padding-inline: 8px;
    font-size: 11.5px;
  }

  .qm-seg.is-content-fit .qm-seg-item {
    min-height: 36px;
    padding-inline: 10px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .qm-seg-thumb,
  .qm-seg-item {
    transition: none;
  }
}
</style>
