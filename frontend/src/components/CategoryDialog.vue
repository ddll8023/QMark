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
import QmButton from './QmButton.vue'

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
        <div class="qm-dialog-head">
          <h2 id="qm-cat-dialog-title">{{ props.category.id === null ? '新建知识库' : '编辑知识库' }}</h2>
        </div>
        <div class="qm-dialog-body">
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
          <!-- 提示行常驻占位：错误出现与消失不推动下方按钮区 -->
          <p class="qm-dialog-msg" role="alert">{{ props.error }}</p>
        </div>
        <div class="qm-dialog-actions">
          <QmButton
            v-if="props.category.id !== null"
            variant="danger"
            size="md"
            :disabled="props.saving"
            @click="emit('delete')"
          >删除知识库</QmButton>
          <span class="qm-spacer"></span>
          <QmButton variant="secondary" size="md" @click="emit('close')">取消</QmButton>
          <QmButton type="submit" variant="primary" size="md" :loading="props.saving" :disabled="!nameValue.trim()">保存</QmButton>
        </div>
      </form>
    </div>
  </Teleport>
</template>
