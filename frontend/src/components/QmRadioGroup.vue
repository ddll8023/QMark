<!-- QmRadioGroup：提交型表单单选控件，统一 radiogroup 语义、roving tabindex 与方向键选中。 -->
<script setup lang="ts" generic="T extends string | number">
import { computed, nextTick, ref, useId } from 'vue'

interface RadioOption<TValue extends string | number> {
  value: TValue
  label: string
  hint?: string
  disabled?: boolean
}

const props = withDefaults(
  defineProps<{
    modelValue: T | null
    options: readonly RadioOption<T>[]
    label: string
    id?: string
    hint?: string
    orientation?: 'horizontal' | 'vertical'
    disabled?: boolean
    /** 放入 role="toolbar" 时方向键只移动焦点，Space 才提交当前选项。 */
    inToolbar?: boolean
  }>(),
  { hint: '', orientation: 'vertical', disabled: false, inToolbar: false },
)

const emit = defineEmits<{ 'update:modelValue': [value: T] }>()

const rootRef = ref<HTMLDivElement | null>(null)
const radioRefs = ref<(HTMLButtonElement | null)[]>([])
const focusedIndex = ref(-1)
const generatedId = useId()
const rootId = computed(() => props.id ?? `qm-radio-group-${generatedId}`)
const selectedIndex = computed(() => props.options.findIndex((option) => option.value === props.modelValue))
const firstEnabledIndex = computed(() => props.options.findIndex((option) => !props.disabled && !option.disabled))
const resolvedOrientation = computed(() => props.options.length > 4 ? 'vertical' : props.orientation)
const focusableIndex = computed(() => {
  const focused = props.options[focusedIndex.value]
  if (focused && !props.disabled && !focused.disabled) return focusedIndex.value
  const selected = props.options[selectedIndex.value]
  if (selected && !props.disabled && !selected.disabled) return selectedIndex.value
  return firstEnabledIndex.value
})

function setRadioRef(index: number, element: unknown): void {
  if (index >= props.options.length) return
  radioRefs.value[index] = element instanceof HTMLButtonElement ? element : null
}

function selectOption(index: number): void {
  const option = props.options[index]
  if (!option || props.disabled || option.disabled) return
  focusedIndex.value = index
  emit('update:modelValue', option.value)
}

function focusOption(index: number): void {
  const option = props.options[index]
  if (!option || props.disabled || option.disabled) return
  focusedIndex.value = index
  const value = option.value
  // emit 后父级可能重排选项；下一帧按值重新定位，避免索引指向另一项。
  void nextTick(() => {
    const currentIndex = props.options.findIndex((item) => item.value === value)
    if (currentIndex >= 0 && !props.options[currentIndex]?.disabled) {
      focusedIndex.value = currentIndex
      radioRefs.value[currentIndex]?.focus()
    }
  })
}

function onFocusIn(event: FocusEvent): void {
  const index = radioRefs.value.findIndex((radio) => radio === event.target)
  if (index >= 0) focusedIndex.value = index
}

function onFocusOut(event: FocusEvent): void {
  if (!(event.relatedTarget instanceof Node) || !rootRef.value?.contains(event.relatedTarget)) {
    focusedIndex.value = -1
  }
}

function onKeydown(event: KeyboardEvent): void {
  const currentIndex = radioRefs.value.findIndex((radio) => radio === event.target)
  const startIndex = currentIndex >= 0 ? currentIndex : focusableIndex.value
  const enabled = props.options
    .map((option, index) => ({ option, index }))
    .filter(({ option }) => !props.disabled && !option.disabled)
    .map(({ index }) => index)
  if (!enabled.length) return

  const direction: Record<string, number> = {
    ArrowRight: 1,
    ArrowDown: 1,
    ArrowLeft: -1,
    ArrowUp: -1,
  }
  let targetIndex: number | undefined
  if (Object.prototype.hasOwnProperty.call(direction, event.key)) {
    const foundPosition = enabled.indexOf(startIndex)
    const position = foundPosition >= 0 ? foundPosition : 0
    targetIndex = enabled[(position + direction[event.key] + enabled.length) % enabled.length]
  } else if (event.key === 'Home') {
    targetIndex = enabled[0]
  } else if (event.key === 'End') {
    targetIndex = enabled[enabled.length - 1]
  } else if (event.key === ' ' && props.inToolbar) {
    event.preventDefault()
    // 工具栏模式 Space 只补选未选项，避免对已选项重复 emit。
    if (startIndex >= 0 && startIndex !== selectedIndex.value) selectOption(startIndex)
    return
  } else if (event.key === ' ' && radioRefs.value.findIndex((radio) => radio === event.target) === selectedIndex.value) {
    // 已选 radio 的 Space 不应重复触发；未选项保留原生按钮激活路径。
    event.preventDefault()
    return
  } else {
    return
  }

  event.preventDefault()
  if (targetIndex === undefined) return
  if (props.inToolbar) focusOption(targetIndex)
  else {
    selectOption(targetIndex)
    focusOption(targetIndex)
  }
}
</script>

<template>
  <div
    ref="rootRef"
    class="qm-radio-group"
    :class="[`is-${resolvedOrientation}`, { 'is-disabled': disabled }]"
  >
    <span :id="`${rootId}-label`" class="qm-radio-group-label">{{ label }}</span>
    <div
      :id="rootId"
      class="qm-radio-options"
      :class="`is-${resolvedOrientation}`"
      role="radiogroup"
      :aria-orientation="resolvedOrientation"
      :aria-labelledby="`${rootId}-label`"
      :aria-describedby="hint ? `${rootId}-hint` : undefined"
      @focusin="onFocusIn"
      @focusout="onFocusOut"
      @keydown="onKeydown"
    >
      <button
        v-for="(option, index) in options"
        :key="`${typeof option.value}:${String(option.value)}`"
        :ref="(element) => setRadioRef(index, element)"
        type="button"
        class="qm-radio-option"
        :class="{ active: option.value === modelValue }"
        role="radio"
        :aria-checked="option.value === modelValue"
        :tabindex="index === focusableIndex ? 0 : -1"
        :disabled="disabled || option.disabled"
        @click="selectOption(index)"
      >
        <span class="qm-radio-control" :class="{ active: option.value === modelValue }" aria-hidden="true">
          <span class="qm-radio-dot" :class="{ active: option.value === modelValue }" />
        </span>
        <span class="qm-radio-copy">
          <span class="qm-radio-label">{{ option.label }}</span>
          <span v-if="option.hint" class="qm-radio-hint">{{ option.hint }}</span>
        </span>
      </button>
    </div>
    <span v-if="hint" :id="`${rootId}-hint`" class="qm-radio-group-hint">{{ hint }}</span>
  </div>
</template>

<style scoped>
.qm-radio-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.qm-radio-group-label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-3);
}

.qm-radio-options {
  display: flex;
  min-width: 0;
}

.qm-radio-options.is-vertical {
  flex-direction: column;
  gap: 2px;
}

.qm-radio-options.is-horizontal {
  flex-direction: row;
  flex-wrap: wrap;
  align-items: center;
  column-gap: 18px;
  row-gap: 2px;
}

.qm-radio-option {
  display: inline-flex;
  align-items: flex-start;
  gap: 8px;
  min-width: 0;
  min-height: 32px;
  padding: 6px 0;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.qm-radio-options.is-horizontal .qm-radio-option {
  flex: none;
}

/* 焦点环落在 16px 圆形控件上，避免整行描边与选项文字争夺层级。 */
.qm-radio-option:focus-visible {
  outline: none;
}

.qm-radio-option:disabled {
  cursor: not-allowed;
  opacity: 0.42;
}

.qm-radio-control {
  display: grid;
  flex: none;
  place-items: center;
  width: 16px;
  height: 16px;
  margin-top: 2px;
  border: 1px solid var(--line-strong);
  border-radius: 50%;
  background: var(--surface);
  transition: border-color 140ms var(--ease);
}

.qm-radio-option:hover:not(:disabled) .qm-radio-control {
  border-color: var(--text-3);
}

.qm-radio-option:focus-visible .qm-radio-control {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.qm-radio-control.active {
  border-color: var(--accent);
}

.qm-radio-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
  transform: scale(0);
  transition: transform 160ms var(--ease);
}

.qm-radio-dot.active {
  transform: scale(1);
}

.qm-radio-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.qm-radio-label {
  font-size: 12.5px;
  line-height: 1.4;
}

.qm-radio-hint,
.qm-radio-group-hint {
  font-size: 11px;
  color: var(--text-3);
}

.qm-radio-group.is-disabled {
  opacity: 0.4;
}

.qm-radio-group.is-disabled .qm-radio-option {
  opacity: 1;
}

@media (pointer: coarse) {
  .qm-radio-option {
    min-width: 44px;
    min-height: 44px;
    padding-block: 12px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .qm-radio-control,
  .qm-radio-dot {
    transition: none;
  }
}
</style>
