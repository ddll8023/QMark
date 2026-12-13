<!-- 编辑作品、专题归属及文本版本；不把收录位置写回作品。 -->
<script setup lang="ts">
import QmButton from "./QmButton.vue"
import { ref } from 'vue'
import AuthorPicker from './AuthorPicker.vue'
import type { BookShelf } from '../api/books'
import { saveWork, type WorkDraft, type WorkDetail } from '../api/works'
import { messageOf } from '../api/client'
import { requestConfirm } from '../composables/useConfirm'

const props = defineProps<{ work?: WorkDetail; shelves: BookShelf[]; shelfId: number | null }>()
const emit = defineEmits<{ cancel: []; saved: [id: number] }>()
const work = props.work
const blank = () => ({ label: '', source: '', content: '' })
const draft = ref<WorkDraft>({
  id: work?.id, title: work?.title ?? '', kind: work?.kind ?? '', tags: [],
  authors: work?.authors.map(item => ({...item})) ?? [],
  shelf_ids: work ? [...work.shelf_ids] : props.shelfId ? [props.shelfId] : [],
  texts: work?.texts.map(item => ({ ...item })) ?? [blank()],
})
const tags = ref(work?.tags.join('，') ?? '')
const index = ref(0)
const saving = ref(false)
const error = ref('')
function toggle(id: number) {
  const ids = draft.value.shelf_ids
  draft.value.shelf_ids = ids.includes(id) ? ids.filter(i => i !== id) : [...ids, id]
}
async function remove() {
  const current = draft.value.texts[index.value]
  if (current.id && work?.sources.some(s => s.text_id === current.id)) {
    error.value = '该版本已被书籍收录，请先从目录解除引用'
    return
  }
  if (await requestConfirm({title: '移除文本版本', description: '保存后该版本的正文无法恢复。', danger: true, confirmLabel: '移除'})) {
    draft.value.texts.splice(index.value, 1)
    index.value = 0
  }
}
async function submit() {
  if (saving.value) return
  saving.value = true
  draft.value.tags = tags.value.split(/[,，]/).map(s => s.trim()).filter(Boolean)
  try {
    emit('saved', (await saveWork(draft.value)).id)
  } catch (reason) {
    error.value = messageOf(reason, '作品保存失败')
  } finally {
    saving.value = false
  }
}

defineExpose({ saving })
</script>

<template>
  <form class="catalog-form" @submit.prevent="submit">
    <div class="catalog-line">
      <h2>{{ work ? '编辑作品' : '新建作品' }}</h2>
      <QmButton :disabled="saving" @click="emit('cancel')">取消</QmButton>
      <QmButton type="submit" variant="primary" :loading="saving">保存作品</QmButton>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <label>篇名<input v-model.trim="draft.title" required maxlength="255" class="qm-input" /></label>
    <AuthorPicker v-model="draft.authors" />
    <div class="catalog-line">
      <input v-model="draft.kind" class="qm-input" placeholder="类型，如诗、散文、论文" aria-label="作品类型" maxlength="64" />
      <input v-model="tags" class="qm-input" aria-label="标签" placeholder="标签，用逗号分隔" />
    </div>
    <div v-if="shelves.length" class="catalog-line">
      专题
      <QmButton v-for="s in shelves" :key="s.id" :aria-pressed="draft.shelf_ids.includes(s.id)" @click="toggle(s.id)">
        {{ draft.shelf_ids.includes(s.id) ? '✓ ' : '' }}{{ s.name }}
      </QmButton>
    </div>
    <div class="catalog-line">
      <QmButton v-for="(v,i) in draft.texts" :key="i" :aria-pressed="index === i" @click="index = i">
        {{ index === i ? '✓ ' : '' }}{{ v.label || '正文 ' + (i + 1) }}
      </QmButton>
      <QmButton variant="text" @click="index = draft.texts.push(blank()) - 1">＋ 文本版本</QmButton>
      <QmButton v-if="draft.texts.length > 1" variant="text" @click="remove">移除当前版本</QmButton>
    </div>
    <div class="catalog-line">
      <input v-model="draft.texts[index].label" class="qm-input" aria-label="版本名" placeholder="版本名（可选）" maxlength="191" />
      <input v-model="draft.texts[index].source" class="qm-input" aria-label="文本出处" placeholder="文本出处" maxlength="512" />
    </div>
    <p v-if="work?.sources.some(s => s.text_id === draft.texts[index].id)">此版本已被收录，修改将同步到引用它的书籍。</p>
    <textarea v-model="draft.texts[index].content" rows="16" class="qm-input" aria-label="作品正文" placeholder="纯文本或 Markdown" />
  </form>
</template>
