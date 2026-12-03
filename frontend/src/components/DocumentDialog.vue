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
import { computed, nextTick, ref, watch } from 'vue'
import type { Category, DocumentSummary } from '../api/types'
import QmButton from './QmButton.vue'
import QmSelect from './QmSelect.vue'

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
const categoryValue = ref<number | null>(null)
const parentValue = ref<number | null>(null)
const targetValue = ref<number | null>(null)
const positionValue = ref<'sibling' | 'child'>('child')
const titleRef = ref<HTMLInputElement | null>(null)
const targetRef = ref<{ focus: () => void } | null>(null)

/** 移动目标：排除自身，空列表时下拉只有占位文案。 */
const targetOptions = computed(() =>
  props.candidates
    .filter((item) => item.id !== props.document?.id)
    .map((item) => ({ value: item.id as number | null, label: item.title })),
)
const categoryOptions = computed(() =>
  props.categories.map((item) => ({ value: item.id as number | null, label: item.name })),
)
/** 上级文档：根层用一个 null 值选项承载，切换知识库时列表随之收窄。 */
const parentOptions = computed<{ value: number | null; label: string }[]>(() => [
  { value: null, label: '根层' },
  ...props.candidates
    .filter((item) => item.id !== props.document?.id && item.category_id === categoryValue.value)
    .map((item) => ({ value: item.id as number | null, label: item.title })),
])

watch(
  () => [props.document, props.moveMode] as const,
  ([document, moveMode]) => {
    if (!document) return
    titleValue.value = document.title || ''
    categoryValue.value =
      document.category_id || props.categories.find((item) => item.is_system)?.id || props.categories[0]?.id || null
    parentValue.value = document.parent_id
    if (moveMode) {
      const options = props.candidates.filter((item) => item.id !== document.id)
      targetValue.value = options[0]?.id ?? null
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
    if (targetValue.value === null) return
    emit('move', { targetId: targetValue.value, position: positionValue.value })
    return
  }
  const value = titleValue.value.trim()
  if (!value || categoryValue.value === null) return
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
        <div class="qm-dialog-head">
          <h2 id="qm-doc-dialog-title">{{ props.moveMode ? '移动' : props.document.is_group ? '分组属性' : '文档属性' }}</h2>
        </div>
        <div class="qm-dialog-body">
          <template v-if="props.moveMode">
            <p class="qm-field-hint">将「{{ props.document.title }}」移到目标文档的位置。</p>
            <label class="qm-field">
              <span class="qm-field-label">目标文档</span>
              <QmSelect
                ref="targetRef"
                v-model="targetValue"
                :options="targetOptions"
                aria-label="目标文档"
                placeholder="选择目标文档"
              />
            </label>
            <div class="qm-field">
              <span class="qm-field-label">位置</span>
              <div class="qm-seg" role="radiogroup" aria-label="移动位置">
                <button
                  type="button"
                  role="radio"
                  class="qm-seg-item"
                  :class="{ active: positionValue === 'child' }"
                  :aria-checked="positionValue === 'child'"
                  @click="positionValue = 'child'"
                >作为其子文档</button>
                <button
                  type="button"
                  role="radio"
                  class="qm-seg-item"
                  :class="{ active: positionValue === 'sibling' }"
                  :aria-checked="positionValue === 'sibling'"
                  @click="positionValue = 'sibling'"
                >作为其同级（排在后面）</button>
              </div>
            </div>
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
              <QmSelect v-model="categoryValue" :options="categoryOptions" aria-label="所属知识库" />
            </label>
            <label class="qm-field">
              <span class="qm-field-label">上级文档</span>
              <QmSelect v-model="parentValue" :options="parentOptions" aria-label="上级文档" />
            </label>
          </template>
          <!-- 提示行常驻占位：错误出现与消失不推动下方按钮区 -->
          <p class="qm-dialog-msg" role="alert">{{ props.error }}</p>
        </div>
        <div class="qm-dialog-actions">
          <QmButton
            v-if="!props.moveMode"
            variant="danger"
            size="md"
            :disabled="props.saving"
            @click="emit('delete')"
          >{{ props.document.is_group ? '删除分组' : '删除文档' }}</QmButton>
          <span class="qm-spacer"></span>
          <QmButton size="md" @click="emit('close')">取消</QmButton>
          <QmButton
            type="submit"
            variant="primary"
            size="md"
            :loading="props.saving"
            :disabled="props.moveMode ? !targetValue : !titleValue.trim() || !categoryValue"
          >{{ props.moveMode ? '移动' : '保存' }}</QmButton>
        </div>
      </form>
    </div>
  </Teleport>
</template>
