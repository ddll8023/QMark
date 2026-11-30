<!-- 文档大纲：按标题层级缩进，点击定位到对应锚点并通知父级更新当前章节。 -->
<script setup lang="ts">
import { computed } from 'vue'
import type { Heading } from '../api/types'

const props = withDefaults(
  defineProps<{
    headings?: Heading[]
    activeAnchor?: string | null
  }>(),
  { headings: () => [], activeAnchor: null },
)

const emit = defineEmits<{ navigate: [anchor: string] }>()

// 一级标题即文档标题，已在中栏标题区单独呈现，不重复作为章节入口。
const chapters = computed<Heading[]>(() => props.headings.filter((heading) => heading.level > 1))

/** 每级缩进 14px，h2 起算；h4–h6 逐级递增，避免深层结构塌在同一档。 */
function indentOf(level: number): string {
  return `${Math.max(0, level - 2) * 14}px`
}

function navigate(anchor: string): void {
  const target = document.getElementById(anchor)
  if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' })
  emit('navigate', anchor)
}
</script>

<template>
  <div class="qm-pane" role="list" aria-label="文档大纲">
    <button
      v-for="heading in chapters"
      :key="heading.anchor"
      type="button"
      role="listitem"
      class="qm-outline-item"
      :class="{ active: activeAnchor === heading.anchor }"
      :style="{ paddingLeft: indentOf(heading.level) }"
      @click="navigate(heading.anchor)"
    >
      <span class="lv" aria-hidden="true">H{{ heading.level }}</span>
      <span>{{ heading.title }}</span>
    </button>
    <p v-if="!chapters.length" class="qm-empty">文档暂无章节标题</p>
  </div>
</template>
