<!-- 独立阅读与版本选择，收录来源按当前文本展示。 -->
<script setup lang="ts">
import QmButton from "./QmButton.vue"
import { computed, ref } from 'vue'
import BookReaderView from './BookReaderView.vue'
import { roles } from '../api/authors'
import type { WorkDetail } from '../api/works'
const props = defineProps<{ work: WorkDetail }>()
const emit = defineEmits<{ author: [id: number]; book: [id: number]; edit: [] }>()
const index = ref(0)
const version = computed(() => props.work.texts[index.value])
const sources = computed(() => props.work.sources.filter(s => s.text_id === version.value?.id))
</script>

<template>
  <article class="catalog-form">
    <div class="catalog-line">
      <h2>{{ work.title }}</h2>
      <span>{{ work.kind }}</span>
      <QmButton v-if="!work.deleted" @click="emit('edit')">编辑作品</QmButton>
    </div>
    <div class="catalog-line">
      <QmButton v-for="a in work.authors" :key="String(a.id) + a.role" variant="text" @click="a.id && emit('author', a.id)">
        {{ a.name }} · {{ roles[a.role] }}
      </QmButton>
      <span v-for="tag in work.tags" :key="tag">{{ tag }}</span>
    </div>
    <div v-if="version" class="catalog-line">
      <QmButton v-for="(t,i) in work.texts" :key="t.id" :aria-pressed="i === index" @click="index = i">
        {{ i === index ? '✓ ' : '' }}{{ t.label || '正文 ' + (i + 1) }}
      </QmButton>
      <span>{{ version.source }}</span>
    </div>
    <div v-if="sources.length" class="catalog-line">
      收录于
      <QmButton v-for="s in sources" :key="s.chapter_id" :disabled="s.deleted" @click="emit('book', s.id)">
        {{ s.title }} · {{ s.entry }}{{ s.deleted ? '（回收站）' : '' }}
      </QmButton>
    </div>
    <BookReaderView v-if="version" :standalone="version.content" />
  </article>
</template>
