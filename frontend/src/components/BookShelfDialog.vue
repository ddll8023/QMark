<!-- 专题书架弹窗：用于创建、重命名、调整父级专题或删除专题（不删除书籍或作品）。 -->
<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import type { BookShelf } from '../api/books'
import type { ShelfTreeNode } from '../composables/useBooks'
import QmButton from './QmButton.vue'
import QmSelect from './QmSelect.vue'

const props = withDefaults(
  defineProps<{
    open: boolean
    shelf?: BookShelf | null
    shelves: ShelfTreeNode[]
    defaultParentId?: number | null
    saving?: boolean
    error?: string | null
  }>(),
  { shelf: null, defaultParentId: null, saving: false, error: null },
)

const emit = defineEmits<{
  submit: [payload: { id?: number; name: string; parent_id: number | null; clear_parent?: boolean; description: string }]
  delete: [id: number]
  close: []
}>()

const isEdit = computed(() => props.shelf !== null)
const name = ref('')
const parentId = ref<number | null>(null)
const description = ref('')
const localError = ref<string | null>(null)
const nameRef = ref<HTMLInputElement | null>(null)

const parentOptions = computed<{ value: number | null; label: string }[]>(() => {
  const selfId = props.shelf?.id ?? null
  return [
    { value: null, label: '顶层专题（无上级）' },
    ...props.shelves
      .filter((s) => s.id !== selfId)
      .map((s) => ({
        value: s.id as number | null,
        label: `${'　'.repeat(s.level)}${s.name}`,
      })),
  ]
})

watch(
  () => [props.open, props.shelf, props.defaultParentId] as const,
  ([open, shelf, defParent]) => {
    if (!open) return
    localError.value = null
    name.value = shelf?.name ?? ''
    parentId.value = shelf ? shelf.parent_id : defParent
    description.value = shelf?.description ?? ''
    nextTick(() => {
      nameRef.value?.focus()
    })
  },
  { immediate: true },
)

function submit(): void {
  if (props.saving) return
  const trimmed = name.value.trim()
  if (!trimmed) {
    localError.value = '专题名称不能为空'
    nameRef.value?.focus()
    return
  }
  emit('submit', {
    id: props.shelf?.id,
    name: trimmed,
    parent_id: parentId.value,
    clear_parent: parentId.value === null,
    description: description.value.trim(),
  })
}
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim" @mousedown.self="emit('close')">
      <form
        class="qm-dialog qm-shelf-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-shelf-dialog-title"
        @submit.prevent="submit"
        @keydown.esc.stop="emit('close')"
      >
        <div class="qm-dialog-head">
          <h2 id="qm-shelf-dialog-title">{{ isEdit ? '编辑专题书架' : '新建专题书架' }}</h2>
        </div>

        <div class="qm-dialog-body qm-shelf-body">
          <label class="qm-field">
            <span class="qm-field-label">专题名称 *</span>
            <input ref="nameRef" v-model="name" class="qm-input" maxlength="128" placeholder="如：明清史料" />
          </label>

          <div class="qm-field">
            <span class="qm-field-label">上级专题</span>
            <QmSelect v-model="parentId" :options="parentOptions" searchable aria-label="上级专题" />
          </div>

          <label class="qm-field">
            <span class="qm-field-label">专题说明</span>
            <textarea
              v-model="description"
              class="qm-input qm-shelf-textarea"
              rows="3"
              maxlength="512"
              placeholder="简述该专题收录范围…"
            />
          </label>
        </div>

        <p class="qm-dialog-msg" role="alert">{{ localError || props.error }}</p>

        <div class="qm-dialog-actions">
          <QmButton
            v-if="isEdit && props.shelf"
            variant="danger"
            size="md"
            :disabled="props.saving"
            @click="emit('delete', props.shelf.id)"
          >删除专题并解除归属</QmButton>
          <span class="qm-spacer"></span>
          <QmButton variant="secondary" size="md" @click="emit('close')">取消</QmButton>
          <QmButton type="submit" variant="primary" size="md" :loading="props.saving">保存</QmButton>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.qm-shelf-dialog {
  width: min(460px, calc(100vw - 24px));
}

.qm-shelf-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.qm-shelf-textarea {
  resize: vertical;
  min-height: 68px;
  font-family: inherit;
}

@media (max-width: 767px) {
  .qm-shelf-dialog .qm-dialog-actions { flex-wrap: wrap; padding: 14px; }
}
</style>
