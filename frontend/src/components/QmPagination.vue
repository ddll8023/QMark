<!-- 分页条：上/下页 + 页码读数。题库左栏固定 288px，放不下折叠页码组，故只保留降级形态；
     需要页码定位的宽容器场景再补完整形态，不在当前唯一使用处预置用不到的控件。 -->
<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  /** 当前页，从 1 起 */
  page: number
  /** 总页数；为 0 时按 1 处理，读数不出现「第 0 / 0 页」 */
  total: number
}>()

const emit = defineEmits<{ 'update:page': [value: number] }>()

const pages = computed<number>(() => Math.max(1, props.total))
const atFirst = computed<boolean>(() => props.page <= 1)
const atLast = computed<boolean>(() => props.page >= pages.value)

/** 越界一律夹到 1..总页数：翻页是纯浏览操作，夹取比报错更省一次交互 */
function go(target: number): void {
  const next = Math.min(Math.max(1, Math.trunc(target)), pages.value)
  if (next === props.page) return
  emit('update:page', next)
}
</script>

<template>
  <nav class="qm-pager" aria-label="分页">
    <button
      type="button"
      class="qm-pager-step"
      :disabled="atFirst"
      aria-label="上一页"
      @click="go(page - 1)"
    >
      <svg class="qm-pager-icon" viewBox="0 0 16 16" aria-hidden="true">
        <path d="M10 3.5 5.5 8 10 12.5" />
      </svg>
    </button>
    <span class="qm-pager-readout" aria-live="polite">第 {{ page }} / {{ pages }} 页</span>
    <button
      type="button"
      class="qm-pager-step"
      :disabled="atLast"
      aria-label="下一页"
      @click="go(page + 1)"
    >
      <svg class="qm-pager-icon" viewBox="0 0 16 16" aria-hidden="true">
        <path d="M6 3.5 10.5 8 6 12.5" />
      </svg>
    </button>
  </nav>
</template>
