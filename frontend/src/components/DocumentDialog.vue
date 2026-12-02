<!-- 文档属性弹窗：编辑标题、分类与上级文档，或以移动模式选择目标文档与层级位置；左下为删除入口。 -->
<script lang="ts">
/** 弹窗只依赖这几个字段，DocumentSummary 与 DocumentDetail 都满足。 */
export interface DocumentDialogTarget {
  id: number
  title: string
  category_id: number
  parent_id: number | null
  is_group: boolean
}

/** 提交给父级的字段：标题已 trim，分类必选（系统暂存箱可作为归属）。 */
export interface DocumentMetaDraft {
  title: string
  categoryId: number
  parentId: number | null
}

/** 移动提交：目标文档标识与相对位置。 */
export interface DocumentMoveDraft {
  targetId: number
  position: 'sibling' | 'child'
}
</script>

<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import type { Category, DocumentSummary } from '../api/types'

const props = withDefaults(
  defineProps<{
    document?: DocumentDialogTarget | null
    categories?: Category[]
    /** 同范围的文档，作为移动目标与上级文档的候选项。 */
    candidates?: DocumentSummary[]
    moveMode?: boolean
    saving?: boolean
    error?: string | null
  }>(),
  { document: null, categories: () => [], candidates: () => [], moveMode: false, saving: false, error: null },
)

const emit = defineEmits<{
  submit: [payload: DocumentMetaDraft]
  move: [payload: DocumentMoveDraft]
  delete: []
  close: []
}>()

const titleValue = ref('')
const categoryValue = ref<number>(0)
const parentValue = ref<number | null>(null)
const targetValue = ref<number>(0)
const positionValue = ref<'sibling' | 'child'>('child')
const titleRef = ref<HTMLInputElement | null>(null)
const targetRef = ref<HTMLSelectElement | null>(null)

watch(
  () => [props.document, props.moveMode] as const,
  ([document, moveMode]) => {
    if (!document) return
    titleValue.value = document.title || ''
    categoryValue.value =
      document.category_id || props.categories.find((item) => item.is_system)?.id || props.categories[0]?.id || 0
    parentValue.value = document.parent_id
    if (moveMode) {
      const options = props.candidates.filter((item) => item.id !== document.id)
      targetValue.value = options[0]?.id ?? 0
      positionValue.value = 'child'
      nextTick(() => targetRef.value?.focus())
    } else {
      nextTick(() => {
        titleRef.value?.focus()
        titleRef.value?.select()
      })
    }
  },
  { immediate: true },
)

function submit(): void {
  if (props.saving) return
  if (props.moveMode) {
    if (!targetValue.value) return
    emit('move', { targetId: targetValue.value, position: positionValue.value })
    return
  }
  const value = titleValue.value.trim()
  if (!value || !categoryValue.value) return
  emit('submit', { title: value, categoryId: categoryValue.value, parentId: parentValue.value })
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
        <h2 id="qm-doc-dialog-title">{{ props.moveMode ? '移动' : props.document.is_group ? '分组属性' : '文档属性' }}</h2>
        <template v-if="props.moveMode">
          <p class="qm-field-hint">将「{{ props.document.title }}」移到目标文档的位置。</p>
          <label class="qm-field">
            <span class="qm-field-label">目标文档</span>
            <select ref="targetRef" v-model="targetValue" class="qm-input" aria-label="目标文档">
              <option v-for="item in props.candidates.filter((entry) => entry.id !== props.document?.id)" :key="item.id" :value="item.id">{{ item.title }}</option>
            </select>
          </label>
          <label class="qm-field">
            <span class="qm-field-label">位置</span>
            <select v-model="positionValue" class="qm-input" aria-label="移动位置">
              <option value="child">作为其子文档</option>
              <option value="sibling">作为其同级（排在后面）</option>
            </select>
          </label>
          <p v-if="!props.candidates.filter((entry) => entry.id !== props.document?.id).length" class="qm-field-error" role="alert">
            当前范围没有其他文档可作为移动目标
          </p>
        </template>
        <template v-else>
          <label class="qm-field">
            <span class="qm-field-label">标题</span>
            <input ref="titleRef" v-model="titleValue" class="qm-input" maxlength="200" aria-label="文档标题" />
          </label>
          <label class="qm-field">
            <span class="qm-field-label">知识库</span>
            <select v-model="categoryValue" class="qm-input" aria-label="所属知识库">
              <option v-for="item in props.categories" :key="item.id" :value="item.id">{{ item.name }}</option>
            </select>
          </label>
          <label class="qm-field">
            <span class="qm-field-label">上级文档</span>
            <select v-model="parentValue" class="qm-input" aria-label="上级文档">
              <option :value="null">根层</option>
              <option
                v-for="item in props.candidates.filter((entry) => entry.id !== props.document?.id && entry.category_id === categoryValue)"
                :key="item.id"
                :value="item.id"
              >{{ item.title }}</option>
            </select>
          </label>
        </template>
        <p v-if="props.error" class="qm-field-error" role="alert">{{ props.error }}</p>
        <div class="qm-dialog-actions">
          <button v-if="!props.moveMode" type="button" class="qm-btn danger" :disabled="props.saving" @click="emit('delete')">{{ props.document.is_group ? '删除分组' : '删除文档' }}</button>
          <span class="qm-spacer"></span>
          <button type="button" class="qm-btn" @click="emit('close')">取消</button>
          <button
            type="submit"
            class="qm-btn primary"
            :disabled="props.saving || (props.moveMode ? !targetValue : !titleValue.trim() || !categoryValue)"
          >
            {{ props.saving ? '保存中…' : props.moveMode ? '移动' : '保存' }}
          </button>
        </div>
      </form>
    </div>
  </Teleport>
</template>
