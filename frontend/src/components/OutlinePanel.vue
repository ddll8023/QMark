<!-- 文档大纲：按标题层级渲染，点击定位到对应锚点并通知父级更新当前章节。 -->
<script setup>
const props = defineProps({
  headings: { type: Array, default: () => [] },
  activeAnchor: { type: String, default: null },
})
const emit = defineEmits(['navigate'])

function navigate(anchor) {
  const target = document.getElementById(anchor)
  if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' })
  emit('navigate', anchor)
}
</script>

<template>
  <div class="qm-pane" role="list" aria-label="文档大纲">
    <button
      v-for="heading in props.headings"
      :key="heading.anchor"
      type="button"
      role="listitem"
      class="qm-outline-item"
      :class="{ active: props.activeAnchor === heading.anchor, lv3: heading.level >= 3 }"
      @click="navigate(heading.anchor)"
    >
      <span aria-hidden="true">H{{ heading.level }}</span>
      <span>{{ heading.title }}</span>
      <span class="uuid" aria-hidden="true">{{ String(heading.anchor).slice(0, 8) }}</span>
    </button>
    <p v-if="!props.headings.length" class="qm-empty">文档暂无标题</p>
  </div>
</template>
