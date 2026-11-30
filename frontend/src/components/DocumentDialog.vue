<!-- 文档属性弹窗：编辑标题与所属分类，左下为删除入口，提交由父级调用接口。 -->
<script lang="ts">
/** 提交给父级的字段：标题已 trim，分类为 null 表示未分类。 */
export interface DocumentMetaDraft {
  title: string
  categoryId: number | null
}
</script>

<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import type { Category, DocumentSummary } from '../api/types'

const props = withDefaults(
  defineProps<{
    document?: DocumentSummary | null
    categories?: Category[]
    saving?: boolean
    error?: string | null
  }>(),
  { document: null, categories: () => [], saving: false, error: null },
)

const emit = defineEmits<{
  submit: [payload: DocumentMetaDraft]
  delete: []
  close: []
}>()

const titleValue = ref('')
const categoryValue = ref<number | null>(null)
const titleRef = ref<HTMLInputElement | null>(null)

watch(
  () => props.document,
  (document) => {
    if (!document) return
    titleValue.value = document.title || ''
    categoryValue.value = document.category_id ?? null
    nextTick(() => {
      titleRef.value?.focus()
      titleRef.value?.select()
    })
  },
  { immediate: true },
)

function submit(): void {
  const value = titleValue.value.trim()
  if (!value || props.saving) return
  emit('submit', { title: value, categoryId: categoryValue.value })
}
</script>

<template>
  <Teleport to="body">
    <div v-if="props.document" class="qm-scrim" @mousedown.self="emit('close')">
      <form
        class="qm-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-doc-dialog-title"
        @submit.prevent="submit"
        @keydown.esc.stop="emit('close')"
      >
        <h2 id="qm-doc-dialog-title">文档属性</h2>
        <label class="qm-field">
          <span class="qm-field-label">标题</span>
          <input ref="titleRef" v-model="titleValue" class="qm-input" maxlength="200" aria-label="文档标题" />
        </label>
        <label class="qm-field">
          <span class="qm-field-label">分类</span>
          <select v-model="categoryValue" class="qm-input" aria-label="所属分类">
            <option :value="null">未分类</option>
            <option v-for="item in props.categories" :key="item.id" :value="item.id">{{ item.name }}</option>
          </select>
        </label>
        <p v-if="props.error" class="qm-field-error" role="alert">{{ props.error }}</p>
        <div class="qm-dialog-actions">
          <button type="button" class="qm-btn danger" :disabled="props.saving" @click="emit('delete')">删除文档</button>
          <span class="qm-spacer"></span>
          <button type="button" class="qm-btn" @click="emit('close')">取消</button>
          <button type="submit" class="qm-btn primary" :disabled="props.saving || !titleValue.trim()">
            {{ props.saving ? '保存中…' : '保存' }}
          </button>
        </div>
      </form>
    </div>
  </Teleport>
</template>
