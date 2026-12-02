<!-- 分类弹窗：新建与重命名共用，编辑态额外提供删除入口。 -->
<script lang="ts">
/** 弹窗入参：id 为 null 表示新建。 */
export interface CategoryDraft {
  id: number | null
  name: string
}
</script>

<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    category?: CategoryDraft | null
    saving?: boolean
    error?: string | null
  }>(),
  { category: null, saving: false, error: null },
)

const emit = defineEmits<{
  submit: [name: string]
  delete: []
  close: []
}>()

const nameValue = ref('')
const nameRef = ref<HTMLInputElement | null>(null)

watch(
  () => props.category,
  (category) => {
    if (!category) return
    nameValue.value = category.name || ''
    nextTick(() => {
      nameRef.value?.focus()
      nameRef.value?.select()
    })
  },
  { immediate: true },
)

function submit(): void {
  const value = nameValue.value.trim()
  if (!value || props.saving) return
  emit('submit', value)
}
</script>

<template>
  <Teleport to="body">
    <div v-if="props.category" class="qm-scrim" @mousedown.self="emit('close')">
      <form
        class="qm-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-cat-dialog-title"
        @submit.prevent="submit"
        @keydown.esc.stop="emit('close')"
      >
        <h2 id="qm-cat-dialog-title">{{ props.category.id === null ? '新建知识库' : '编辑知识库' }}</h2>
        <label class="qm-field">
          <span class="qm-field-label">名称</span>
          <input
            ref="nameRef"
            v-model="nameValue"
            class="qm-input"
            maxlength="100"
            placeholder="知识库名称"
            aria-label="知识库名称"
          />
        </label>
        <p v-if="props.error" class="qm-field-error" role="alert">{{ props.error }}</p>
        <div class="qm-dialog-actions">
          <button
            v-if="props.category.id !== null"
            type="button"
            class="qm-btn danger"
            :disabled="props.saving"
            @click="emit('delete')"
          >删除知识库</button>
          <span class="qm-spacer"></span>
          <button type="button" class="qm-btn" @click="emit('close')">取消</button>
          <button type="submit" class="qm-btn primary" :disabled="props.saving || !nameValue.trim()">
            {{ props.saving ? '保存中…' : '保存' }}
          </button>
        </div>
      </form>
    </div>
  </Teleport>
</template>
