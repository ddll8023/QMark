<!-- 历史版本面板：列出保存前的正文快照，点击把该版本载入编辑器，由用户再次保存才落库。 -->
<script setup>
import { absoluteTime, formatWords, relativeTime } from '../utils/format.js'

defineProps({
  revisions: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  error: { type: String, default: null },
  appliedId: { type: Number, default: null },
})
const emit = defineEmits(['select', 'retry'])
</script>

<template>
  <div class="qm-pane" role="list" aria-label="历史版本">
    <p v-if="error" class="qm-rev-error" role="alert">
      {{ error }}
      <button type="button" class="qm-rev-retry" @click="emit('retry')">重试</button>
    </p>
    <p v-else-if="loading" class="qm-empty">加载中…</p>
    <template v-else-if="revisions.length">
      <p class="qm-rev-hint">点击版本载入编辑器，保存后才覆盖正文</p>
      <button
        v-for="item in revisions"
        :key="item.id"
        type="button"
        role="listitem"
        class="qm-rev"
        :class="{ active: appliedId === item.id }"
        :title="absoluteTime(item.created_at)"
        @click="emit('select', item.id)"
      >
        <span class="qm-rev-row">
          <span class="qm-rev-time">{{ relativeTime(item.created_at) }}</span>
          <span class="qm-rev-badge" v-if="appliedId === item.id">已载入</span>
          <span class="qm-rev-words">{{ formatWords(item.word_count) }}</span>
        </span>
        <span class="qm-rev-title">{{ item.title }}</span>
      </button>
    </template>
    <p v-else class="qm-empty">保存过正文才会有版本</p>
  </div>
</template>
