<!-- 作品抽屉内详情：元信息、版本切换、收录书籍跳转与正文阅读。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { roles } from '../api/authors'
import type { WorkDetail } from '../api/works'
import BookReaderView from './BookReaderView.vue'
import QmButton from './QmButton.vue'
import QmSegmented from './QmSegmented.vue'
import QmSelect from './QmSelect.vue'

const props = defineProps<{ work: WorkDetail }>()
const emit = defineEmits<{ author: [id: number]; book: [id: number] }>()

const index = ref(0)
watch(() => props.work.texts.length, (len) => {
  if (index.value >= len) index.value = 0
})
const version = computed(() => props.work.texts[index.value])
const versionOptions = computed(() => props.work.texts.map((text, textIndex) => ({
  value: text.id,
  label: text.label || `正文 ${textIndex + 1}`,
  id: `qm-work-text-tab-${text.id}`,
  controls: 'qm-work-text-panel',
})))
const sources = computed(() => props.work.sources.filter((s) => s.text_id === version.value?.id))

function selectVersion(id: number | null): void {
  if (id === null) return
  const nextIndex = props.work.texts.findIndex((text) => text.id === id)
  if (nextIndex >= 0) index.value = nextIndex
}
</script>

<template>
  <article class="qm-work-detail">
    <header class="qm-work-head">
      <div class="qm-work-title-row">
        <h2 class="qm-work-title">{{ work.title }}</h2>
        <span v-if="work.kind" class="qm-badge">{{ work.kind }}</span>
      </div>
      <div class="qm-work-meta">
        <template v-for="a in work.authors" :key="String(a.id) + a.role">
          <QmButton v-if="a.id" variant="text" size="sm" @click="emit('author', a.id)">
            {{ a.name }} · {{ roles[a.role] }}
          </QmButton>
          <span v-else class="qm-muted">{{ a.name }} · {{ roles[a.role] }}</span>
        </template>
        <span v-for="tag in work.tags" :key="tag" class="qm-badge"># {{ tag }}</span>
      </div>
    </header>

    <section v-if="version" class="qm-work-sec">
      <div class="qm-work-sec-label">文本版本</div>
      <div class="qm-work-ver-row">
        <span v-if="work.texts.length === 1" class="qm-badge">{{ version.label || '正文 1' }}</span>
        <QmSegmented
          v-else-if="work.texts.length <= 4"
          :model-value="version.id"
          :options="versionOptions"
          mode="tabs"
          label="文本版本"
          id="qm-work-text-tabs"
          fit="content"
        />
        <QmSelect
          v-else
          :model-value="version.id"
          :options="versionOptions"
          aria-label="文本版本"
          @update:model-value="selectVersion"
        />
        <span v-if="version.source" class="qm-work-source">出处：{{ version.source }}</span>
      </div>
    </section>

    <section v-if="sources.length" class="qm-work-sec">
      <div class="qm-work-sec-label">收录于书籍</div>
      <div class="qm-work-sources">
        <QmButton
          v-for="s in sources"
          :key="s.chapter_id"
          variant="secondary"
          size="sm"
          :disabled="s.deleted"
          @click="emit('book', s.id)"
        >
          {{ s.title }} · {{ s.entry }}{{ s.deleted ? '（回收站）' : '' }}
        </QmButton>
      </div>
    </section>

    <div
      v-if="version"
      id="qm-work-text-panel"
      class="qm-work-reader"
      :role="work.texts.length > 1 && work.texts.length <= 4 ? 'tabpanel' : 'region'"
      :aria-labelledby="work.texts.length > 1 && work.texts.length <= 4 ? `qm-work-text-tab-${version.id}` : undefined"
      :aria-label="work.texts.length === 1 || work.texts.length > 4 ? '作品文本' : undefined"
    >
      <BookReaderView :standalone="version.content" />
    </div>
  </article>
</template>

<style scoped>
.qm-work-detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.qm-work-head {
  padding-bottom: 14px;
  border-bottom: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.qm-work-title-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}
.qm-work-title {
  margin: 0;
  font-size: 18px;
  font-weight: 650;
  color: var(--text);
}
.qm-work-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.qm-work-sec {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.qm-work-sec-label {
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--text-3);
}
.qm-work-ver-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.qm-work-source {
  font-size: 12px;
  color: var(--text-2);
}
.qm-work-sources {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.qm-work-reader {
  padding-top: 4px;
}
.qm-badge {
  display: inline-block;
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--chip);
  color: var(--text-2);
  white-space: nowrap;
}
.qm-muted {
  font-size: 12.5px;
  color: var(--text-2);
}
@media (max-width: 767px) {
  /* 多版本并存时版本分段在窄屏内部横滚，不撑破抽屉宽度 */
  .qm-work-ver-row .qm-seg { max-width: 100%; overflow-x: auto; scrollbar-width: none; }
  .qm-work-ver-row .qm-seg::-webkit-scrollbar { display: none; }
}
</style>
