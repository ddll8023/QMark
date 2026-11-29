<!-- 关联题目面板：按整篇文档或当前章节展示题目，做题与新建入口留待阶段三。 -->
<script setup>
const props = defineProps({
  questions: { type: Array, default: () => [] },
  scope: { type: String, default: 'document' },
  activeAnchor: { type: String, default: null },
  headings: { type: Array, default: () => [] },
})
const emit = defineEmits(['scope-change'])

const typeLabel = {
  single_choice: '单选',
  short_answer: '简答',
  concept_derivation: '概念/推导',
}

function linkLabel(question) {
  const link = question.links?.[0]
  if (!link) return '整篇文档'
  const heading = props.headings.find((item) => item.anchor === link.section_anchor)
  return heading ? heading.title : link.section_title || '章节已变更'
}
</script>

<template>
  <div class="qm-pane">
    <div class="qm-filterbar" role="group" aria-label="关联范围筛选">
      <button
        type="button"
        class="qm-chip"
        :class="{ active: props.scope === 'section' }"
        :aria-pressed="props.scope === 'section'"
        :disabled="!props.activeAnchor"
        @click="emit('scope-change', 'section')"
      >当前章节</button>
      <button
        type="button"
        class="qm-chip"
        :class="{ active: props.scope === 'document' }"
        :aria-pressed="props.scope === 'document'"
        @click="emit('scope-change', 'document')"
      >整篇文档</button>
    </div>

    <div v-for="question in props.questions" :key="question.id" class="qm-qcard">
      <div class="qm-qmeta">
        <span class="qm-badge type">{{ typeLabel[question.type] || question.type }}</span>
        <span class="qm-badge">{{ linkLabel(question) }}</span>
      </div>
      <div class="qm-qstem">{{ question.stem }}</div>
      <span class="qm-qlink" aria-disabled="true">回看原文 · 做题入口待阶段三</span>
    </div>
    <p v-if="!props.questions.length" class="qm-empty">当前范围暂无关联题目</p>
  </div>
</template>
