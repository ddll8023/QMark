<!-- 在章节或章内小节处单向链接已有作品：只建跳转软链接，不改章节正文与作品。 -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import QmButton from './QmButton.vue'
import QmPagination from './QmPagination.vue'
import QmSelect from './QmSelect.vue'
import { useWorks } from '../composables/useWorks'
import { createChapterLink } from '../api/books'
import { messageOf } from '../api/client'

const props = withDefaults(
  defineProps<{
    chapterId: number
    chapterTitle: string
    headings?: { anchor: string; title: string; level: number }[]
  }>(),
  { headings: () => [] },
)
const emit = defineEmits<{ close: []; added: [] }>()
const { filters, data, busy, error, reload, page, pages } = useWorks()
/** 空值即章级挂点；小节锚点来自章节正文标题。 */
const anchor = ref('')
const linking = ref(0)
const failure = ref('')
const anchorOptions = computed(() => [
  { value: '', label: `章级：${props.chapterTitle}` },
  ...props.headings.map(h => ({ value: h.anchor, label: h.title })),
])

async function link(workId: number): Promise<void> {
  if (linking.value) return
  linking.value = workId
  failure.value = ''
  try {
    await createChapterLink({
      chapter_id: props.chapterId,
      work_id: workId,
      anchor: anchor.value || null,
    })
    emit('added')
  } catch (reason) {
    failure.value = messageOf(reason, '链接作品失败')
  } finally {
    linking.value = 0
  }
}
</script>

<template>
  <section class="work-link-picker" @keydown.esc="!linking && emit('close')">
    <header>
      <h2>链接作品</h2>
      <QmButton :disabled="Boolean(linking)" @click="emit('close')">返回阅读</QmButton>
    </header>
    <p class="work-link-picker-hint">单向跳转链接，不改变章节正文，也不影响作品删除。</p>
    <label class="work-link-picker-anchor">
      <span>挂接位置</span>
      <QmSelect v-model="anchor" :options="anchorOptions" searchable aria-label="选择挂接位置" />
    </label>
    <p v-if="failure" role="alert">{{ failure }}</p>
    <input v-model="filters.keyword" class="qm-input" aria-label="搜索篇名" placeholder="搜索篇名" />
    <p v-if="error" role="alert">{{ error }} <QmButton @click="reload()">重试</QmButton></p>
    <p v-else-if="busy" role="status">正在加载…</p>
    <p v-else-if="!data?.total">未找到匹配结果</p>
    <div v-else class="work-link-picker-list">
      <QmButton
        v-for="w in data?.items ?? []"
        :key="w.id"
        variant="text"
        :disabled="Boolean(linking)"
        @click="link(w.id)"
      >
        {{ w.title }}<template v-if="w.authors.length">　{{ w.authors.map(a => a.name).join('、') }}</template>
      </QmButton>
    </div>
    <QmPagination v-if="pages > 1" v-model:page="page" :total="pages" />
  </section>
</template>

<style scoped>
.work-link-picker { margin:0 auto; padding:24px; width:min(100%,760px); display:flex; flex-direction:column; gap:12px; overflow:auto; align-items:flex-start; overflow-wrap:anywhere }
.work-link-picker header { display:flex; width:100%; align-items:center; justify-content:space-between }
.work-link-picker-hint { margin:0; font-size:12px; color:var(--text-3); }
.work-link-picker-anchor { display:flex; align-items:center; gap:8px; font-size:12.5px; color:var(--text-2); }
.work-link-picker-list { display:flex; flex-direction:column; align-items:flex-start; gap:2px; }
@media (max-width: 767px) {
  .work-link-picker { padding: 14px; }
  .work-link-picker .qm-btn { white-space: normal; height: auto; min-height: 34px; padding: 6px 10px; line-height: 1.45; text-align: left; max-width: 100%; }
}
</style>
