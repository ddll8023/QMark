<!-- 下拉选择：替代原生 select，触发器与 .qm-input 同观感，选项列表以 listbox 浮层承载。
     菜单 Teleport 到 body 并用 fixed 定位——弹窗正文是滚动容器，菜单留在原地会被 overflow 裁掉。
     searchable 用于选项多的场景（如文档列表）：浮层顶部给一个过滤输入，列表随之收窄。
     定位与关闭统一走 useAnchoredLayer，与其他锚定浮层共用同一份实现。 -->
<script setup lang="ts" generic="T extends string | number | null">
import { computed, ref, watch } from 'vue'
import { useAnchoredLayer } from '../composables/useAnchoredLayer'

const props = withDefaults(
  defineProps<{
    modelValue?: T
    options: { value: T; label: string }[]
    placeholder?: string
    disabled?: boolean
    ariaLabel?: string
    /** 选项超过一屏时开启：浮层内的过滤输入只作用于本次展开，关闭即清空。 */
    searchable?: boolean
    searchPlaceholder?: string
  }>(),
  { placeholder: '请选择', disabled: false, ariaLabel: '', searchable: false, searchPlaceholder: '搜索…' },
)

const emit = defineEmits<{ 'update:modelValue': [value: T] }>()

/** 菜单最大高与项高取自 form/select.md：232px 上限、项高不低于 32px。 */
const MENU_MAX_HEIGHT = 232
const OPTION_HEIGHT = 32

const { open, triggerRef, layerRef, layerStyle, show, hide, toggle } = useAnchoredLayer({
  maxHeight: MENU_MAX_HEIGHT,
  // 搜索框（含下边距）占 40px，需要在可用高度里预留
  contentHeight: () => {
    const rows = Math.min(props.options.length, Math.floor(MENU_MAX_HEIGHT / OPTION_HEIGHT))
    return rows * OPTION_HEIGHT + 10 + (props.searchable ? 40 : 0)
  },
  minHeight: OPTION_HEIGHT + 12,
  /** 菜单层级：高于弹窗遮罩（100），低于确认框（110）。 */
  zIndex: 105,
})

const active = ref(0)
const query = ref('')
const listRef = ref<HTMLUListElement | null>(null)
const searchRef = ref<HTMLInputElement | null>(null)

/** 过滤只影响浮层内的候选集，触发器回显始终按全量选项查找。 */
const visibleOptions = computed<{ value: T; label: string }[]>(() => {
  const keyword = query.value.trim().toLowerCase()
  if (!props.searchable || !keyword) return props.options
  return props.options.filter((item) => item.label.toLowerCase().includes(keyword))
})

const selectedIndex = computed(() =>
  props.options.findIndex((item) => item.value === props.modelValue),
)
const selected = computed<{ value: T; label: string } | null>(() =>
  selectedIndex.value >= 0 ? props.options[selectedIndex.value] : null,
)
/** 展开时定位到已选项在候选集中的位置。 */
const activeFromSelected = computed(() =>
  visibleOptions.value.findIndex((item) => item.value === props.modelValue),
)

function focusOption(index: number): void {
  if (!visibleOptions.value.length) return
  active.value = (index + visibleOptions.value.length) % visibleOptions.value.length
  const items = listRef.value?.querySelectorAll<HTMLElement>('[role="option"]')
  items?.[active.value]?.focus()
}

async function openMenu(startIndex?: number): Promise<void> {
  if (props.disabled || !props.options.length) return
  query.value = ''
  active.value = startIndex ?? (activeFromSelected.value >= 0 ? activeFromSelected.value : 0)
  await show()
  // searchable 时先落焦点在输入框，按 ↓ 再移入列表
  if (props.searchable) searchRef.value?.focus()
  else focusOption(active.value)
}

function pick(index: number): void {
  const option = visibleOptions.value[index]
  if (!option) return
  emit('update:modelValue', option.value)
  hide(true)
}

function onTriggerKey(event: KeyboardEvent): void {
  // 展开后焦点已移交选项，键位由菜单统一处理。
  if (open.value || props.disabled) return
  if (event.key === 'Enter' || event.key === ' ' || event.key === 'ArrowDown') {
    event.preventDefault()
    void openMenu()
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    void openMenu(visibleOptions.value.length - 1)
  }
}

/** 搜索框内：↓ 移入列表，Enter 选中高亮项，Esc 关闭。按键不再冒泡到列表键位处理。 */
function onSearchKey(event: KeyboardEvent): void {
  event.stopPropagation()
  if (event.key === 'ArrowDown') {
    event.preventDefault()
    focusOption(0)
    return
  }
  if (event.key === 'Enter') {
    event.preventDefault()
    pick(active.value)
    return
  }
  if (event.key === 'Escape') {
    event.preventDefault()
    hide(true)
  }
}

function onMenuKey(event: KeyboardEvent): void {
  // Tab 离开：先收起菜单并把焦点落回触发器，浏览器原生 Tab 再从这里前进，焦点不会掉到 body
  if (event.key === 'Tab') {
    hide(true)
    return
  }
  const actions: Record<string, () => void> = {
    ArrowDown: () => focusOption(active.value + 1),
    ArrowUp: () => focusOption(active.value - 1),
    Home: () => focusOption(0),
    End: () => focusOption(visibleOptions.value.length - 1),
    Enter: () => pick(active.value),
    ' ': () => pick(active.value),
    Escape: () => hide(true),
  }
  const action = actions[event.key]
  if (!action) return
  event.preventDefault()
  // 菜单已 Teleport 到 body：Esc 不拦住的话会继续冒泡到 document，外层浮层的监听器会把外层一起关掉
  if (event.key === 'Escape') event.stopPropagation()
  action()
}

watch(
  () => props.disabled,
  (disabled) => {
    if (disabled) hide(false)
  },
)

// 过滤后行数变少时把高亮夹回范围内，避免指向不存在的行
watch(visibleOptions, () => {
  const last = visibleOptions.value.length - 1
  if (active.value > last) active.value = Math.max(0, last)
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
      <svg class="qm-select-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="m6 9 6 6 6-6" />
      </svg>
    </button>
    <Teleport to="body">
      <div
        v-if="open"
        ref="layerRef"
        class="qm-select-menu"
        :class="{ 'has-search': searchable }"
        :style="layerStyle"
        @keydown="onMenuKey"
      >
        <input
          v-if="searchable"
          ref="searchRef"
          v-model="query"
          class="qm-input qm-select-search"
          type="text"
          spellcheck="false"
          :placeholder="searchPlaceholder"
          :aria-label="searchPlaceholder"
          @keydown="onSearchKey"
        />
        <ul ref="listRef" class="qm-select-list" role="listbox" tabindex="-1">
          <li
            v-for="(item, index) in visibleOptions"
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
            <svg v-if="item.value === modelValue" class="qm-select-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="m5 12 5 5L19 7" />
            </svg>
          </li>
        </ul>
        <p v-if="!visibleOptions.length" class="qm-select-empty">没有匹配项</p>
      </div>
    </Teleport>
  </div>
</template>
