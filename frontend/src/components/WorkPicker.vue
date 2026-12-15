<!-- 从现有作品选择一个确切文本版本加入目录。 -->
<script setup lang="ts">
import QmButton from "./QmButton.vue"
import { ref } from 'vue'
import QmPagination from './QmPagination.vue'
import { useWorks } from '../composables/useWorks'
import { useCatalogRequest } from '../composables/useAuthors'
import { getWork } from '../api/works'
import { createBookChapter } from '../api/books'
import { messageOf } from '../api/client'
const props = defineProps<{ bookId: number }>()
const emit = defineEmits<{ close: []; added: [id: number] }>()
const { filters, data, busy, error, reload, page, pages } = useWorks()
const chosen = ref(0)
const saving = ref(false)
const failure = ref('')
const detail = useCatalogRequest(signal => chosen.value ? getWork(chosen.value, signal) : Promise.resolve(null), () => chosen.value)
async function include(textId: number) {
  const work = detail.data.value
  if (!work || saving.value) return
  saving.value = true
  try {
    const result = await createBookChapter({book_id: props.bookId, title: work.title, text_id: textId})
    emit('added', result.id)
  } catch (reason) {
    failure.value = messageOf(reason, '收录失败')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="work-picker" @keydown.esc="!saving && emit('close')">
    <header><h2>收录作品</h2><QmButton :disabled="saving" @click="emit('close')">返回阅读</QmButton></header>
    <p v-if="failure" role="alert">{{ failure }}</p>
    <template v-if="chosen">
      <QmButton :disabled="saving" @click="chosen = 0">← 重选</QmButton>
      <p v-if="detail.error.value" role="alert">{{ detail.error.value }} <QmButton @click="detail.reload()">重试</QmButton></p>
      <h3>{{ detail.data.value?.title }}</h3>
      <div v-for="(v,i) in detail.data.value?.texts" :key="v.id">
        <p>{{ v.source }}　{{ v.content.slice(0, 80) }}</p>
        <QmButton :disabled="saving" @click="include(v.id)">收录 · {{ v.label || '正文 ' + (i + 1) }}</QmButton>
      </div>
    </template>
    <template v-else>
      <input v-model="filters.keyword" class="qm-input" aria-label="搜索篇名" placeholder="搜索篇名" />
    <p v-if="error" role="alert">{{ error }} <QmButton @click="reload()">重试</QmButton></p>
    <p v-else-if="busy" role="status">正在加载…</p>
    <p v-else-if="!data?.total">未找到匹配结果</p>
      <QmButton v-for="w in data?.items" :key="w.id" variant="text" @click="chosen = w.id">
        {{ w.title }}　{{ w.authors.map(a => a.name).join('、') }}
      </QmButton>
    <QmPagination v-if="pages > 1" v-model:page="page" :total="pages" />
    </template>
  </section>
</template>
<style scoped>
.work-picker { margin:0 auto; padding:24px; width:min(100%,760px); display:flex; flex-direction:column; gap:12px; overflow:auto; align-items:flex-start; overflow-wrap:anywhere }
header { display:flex; width:100%; align-items:center; justify-content:space-between }
@media (max-width: 767px) {
  .work-picker { padding: 14px; }
  /* 长篇名与作者在窄屏换行，不再以 nowrap 撑破容器 */
  .work-picker .qm-btn { white-space: normal; height: auto; min-height: 34px; padding: 6px 10px; line-height: 1.45; text-align: left; max-width: 100%; }
}
</style>
