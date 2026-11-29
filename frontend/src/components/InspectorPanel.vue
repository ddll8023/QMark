<!-- 右栏容器：在文档大纲与关联题目间切换。 -->
<script setup>
import { ref } from 'vue'
import OutlinePanel from './OutlinePanel.vue'
import LinkedQuestionsPanel from './LinkedQuestionsPanel.vue'

const props = defineProps({
  headings: { type: Array, default: () => [] },
  activeAnchor: { type: String, default: null },
  questions: { type: Array, default: () => [] },
  scope: { type: String, default: 'document' },
})
const emit = defineEmits(['navigate', 'scope-change'])
const tab = ref('outline')
</script>

<template>
  <aside class="qm-right" aria-label="文档辅助面板">
    <div class="qm-tabs" role="tablist" aria-label="辅助面板切换">
      <button
        type="button"
        role="tab"
        class="qm-tab"
        :class="{ active: tab === 'outline' }"
        :aria-selected="tab === 'outline'"
        @click="tab = 'outline'"
      >文档大纲</button>
      <button
        type="button"
        role="tab"
        class="qm-tab"
        :class="{ active: tab === 'questions' }"
        :aria-selected="tab === 'questions'"
        @click="tab = 'questions'"
      >关联题目</button>
    </div>
    <OutlinePanel
      v-show="tab === 'outline'"
      :headings="props.headings"
      :active-anchor="props.activeAnchor"
      @navigate="(anchor) => emit('navigate', anchor)"
    />
    <LinkedQuestionsPanel
      v-show="tab === 'questions'"
      :questions="props.questions"
      :scope="props.scope"
      :active-anchor="props.activeAnchor"
      :headings="props.headings"
      @scope-change="(value) => emit('scope-change', value)"
    />
  </aside>
</template>
