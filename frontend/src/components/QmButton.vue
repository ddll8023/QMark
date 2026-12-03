<!-- 统一按钮：语义变体 × 三档尺寸 × 加载态 × 纯图标形态，样式全部复用 tokens.css 的 .qm-btn 体系。 -->
<script setup lang="ts">
import { computed, ref } from 'vue'

type Variant = 'primary' | 'secondary' | 'text' | 'danger' | 'danger-solid'
type Size = 'sm' | 'md' | 'lg'

const props = withDefaults(
  defineProps<{
    /** 语义变体：不可逆且需强提示用 danger（实底红），次要操作 secondary，低权重 text */
    variant?: Variant
    /** 尺寸档：sm 28 / md 34 / lg 44，圆角与字号随档 */
    size?: Size
    type?: 'button' | 'submit' | 'reset'
    disabled?: boolean
    /** 加载中：保留按钮宽度、以 spinner 替换内容，同时阻止重复提交 */
    loading?: boolean
    /** 纯图标按钮：宽高相等，默认插槽放 SVG */
    iconOnly?: boolean
    /** 纯图标时必填，供屏幕阅读器识别 */
    ariaLabel?: string
  }>(),
  { variant: 'secondary', size: 'sm', type: 'button', disabled: false, loading: false, iconOnly: false },
)

const emit = defineEmits<{ click: [event: MouseEvent] }>()

const buttonEl = ref<HTMLButtonElement | null>(null)

// 类型层无法覆盖运行期动态传入的组合，这里补兜底告警
if (props.iconOnly && !props.ariaLabel) {
  console.warn('[QmButton] iconOnly 必须提供 ariaLabel')
}

/** 禁用与加载同样拦截点击，避免慢请求下重复提交 */
const blocked = computed(() => props.disabled || props.loading)

function onClick(event: MouseEvent): void {
  if (blocked.value) {
    event.preventDefault()
    return
  }
  emit('click', event)
}

// 供父级直接调用（如确认框把默认焦点放在取消）
defineExpose({ focus: () => buttonEl.value?.focus() })
</script>

<template>
  <button
    ref="buttonEl"
    :type="type"
    :disabled="blocked"
    :aria-busy="loading || undefined"
    :aria-label="ariaLabel || undefined"
    class="qm-btn"
    :class="[
      { 'is-loading': loading, 'is-icon': iconOnly },
      variant !== 'secondary' && variant,
      size === 'md' && 'qm-btn-md',
      size === 'lg' && 'qm-btn-lg',
    ]"
    @click="onClick"
  >
    <span v-if="loading" class="qm-btn-spinner" aria-hidden="true" />
    <span class="qm-btn-label">
      <slot name="icon" />
      <slot />
    </span>
  </button>
</template>
