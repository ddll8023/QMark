<!-- 题目只读预览：默认收起答案，点「先自己想一遍」才标出正确答案并展开解析。
     不承载作答状态，判对仍在题库页；阅读侧只解决「不跳页也能看题」。 -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import type { QuestionDetail } from '../api/types'
import { renderMarkdown } from '../utils/markdown'

const props = defineProps<{ question: QuestionDetail }>()

/** 默认不剧透：先让人自己回想，再展开答案。 */
const revealed = ref(false)

const TYPE_LABEL: Record<string, string> = {
  single_choice: '单选',
  short_answer: '简答',
  concept_derivation: '概念/推导',
}

const isChoice = computed<boolean>(() => props.question.type === 'single_choice')

function linkLabel(link: { document_title: string; section_title: string }): string {
  return link.section_title ? `${link.document_title} › ${link.section_title}` : `${link.document_title}（整篇）`
}
</script>

<template>
  <div class="qm-qprev">
    <div class="qm-qprev-head">
      <span class="qm-qb-badge" :data-type="question.type">{{ TYPE_LABEL[question.type] }}</span>
      <span>{{ question.category_name || '未分类' }}</span>
      <span
        v-for="link in question.links"
        :key="`${link.document_id}-${link.section_anchor}`"
        class="qm-qprev-link"
        :class="{ gone: link.document_deleted }"
      >{{ linkLabel(link) }}{{ link.document_deleted ? '（原文已删除）' : '' }}</span>
    </div>

    <div class="qm-qprev-body">
      <div class="qm-qb-stem" v-html="renderMarkdown(question.stem)"></div>

      <div v-if="isChoice" class="qm-qb-options">
        <div
          v-for="option in question.options"
          :key="option.key"
          class="qm-qb-option"
          :class="{ right: revealed && option.key === question.answer }"
        >
          <span class="qm-qb-option-key">{{ option.key }}</span>
          <span class="qm-qb-option-body" v-html="renderMarkdown(option.content)"></span>
          <span v-if="revealed && option.key === question.answer" class="qm-qb-option-mark">✓</span>
        </div>
      </div>

      <div v-if="revealed" class="qm-qb-answer">
        <h3>{{ isChoice ? '解析' : '参考答案' }}</h3>
        <div v-if="!isChoice" class="qm-qb-prose" v-html="renderMarkdown(question.answer)"></div>
        <div v-if="question.analysis" class="qm-qb-analysis" v-html="renderMarkdown(question.analysis)"></div>
      </div>
      <button v-else type="button" class="qm-qb-reveal" @click="revealed = true">
        <strong>先自己想一遍</strong>
        <span>再展开参考答案与解析</span>
      </button>
    </div>
  </div>
</template>
