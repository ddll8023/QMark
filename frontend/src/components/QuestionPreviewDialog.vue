<!-- 题目预览弹窗：阅读侧点题目条目就地查看，Esc 与遮罩关闭；要作答或编辑仍走「在题库打开」。
     外框复用题目弹窗的三段骨架与固定高度，打开即占满预定高度，加载完成不会跳尺寸。 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { fetchQuestion } from '../api/questions'
import { messageOf } from '../api/client'
import type { QuestionDetail } from '../api/types'
import QmButton from './QmButton.vue'
import QuestionPreview from './QuestionPreview.vue'

const props = defineProps<{ questionId: number }>()

const emit = defineEmits<{
  close: []
  'open-bank': [id: number]
}>()

const question = ref<QuestionDetail | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const closeRef = ref<InstanceType<typeof QmButton> | null>(null)
/** 关闭后把焦点还给触发条目，键盘用户不丢失位置。 */
let lastFocused: HTMLElement | null = null

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') emit('close')
}

onMounted(async () => {
  lastFocused = document.activeElement as HTMLElement | null
  document.addEventListener('keydown', onKeydown)
  await nextTick()
  closeRef.value?.focus()
  try {
    question.value = await fetchQuestion(props.questionId)
  } catch (cause) {
    error.value = messageOf(cause, '题目加载失败')
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKeydown)
  lastFocused?.focus()
  lastFocused = null
})
</script>

<template>
  <Teleport to="body">
    <div class="qm-scrim" @click.self="emit('close')">
      <div class="qm-qdialog qm-qview" role="dialog" aria-modal="true" aria-labelledby="qm-qview-title">
        <div class="qm-qdialog-head">
          <h2 id="qm-qview-title">题目详情</h2>
          <QmButton ref="closeRef" icon-only aria-label="关闭" @click="emit('close')">
            <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
              <path d="M4 4l8 8M12 4l-8 8" />
            </svg>
          </QmButton>
        </div>

        <div class="qm-qdialog-body">
          <p v-if="loading" class="qm-qview-state">加载中…</p>
          <p v-else-if="error" class="qm-qview-state error" role="alert">{{ error }}</p>
          <QuestionPreview v-else-if="question" :question="question" />
        </div>

        <div class="qm-qdialog-foot">
          <QmButton size="md" @click="emit('close')">关闭</QmButton>
          <QmButton variant="primary" size="md" :disabled="!question" @click="emit('open-bank', props.questionId)">
            在题库打开
          </QmButton>
        </div>
      </div>
    </div>
  </Teleport>
</template>
