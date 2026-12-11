<!-- 出题设置：抽题范围沿用题库当前筛选，这里只收题量、题型与加权三项。
     范围不在弹窗里重选——题库工具条已经有一套筛选，弹窗再放一套会出现「弹窗条件与列表不一致」的分叉。
     宽度比确认框略宽，容纳三档题型分段与题量步进器。 -->
<script setup lang="ts">
import { computed } from 'vue'
import QmButton from './QmButton.vue'
import type { QuizTypeChoice } from '../composables/useQuizRun'

const props = withDefaults(
  defineProps<{
    count: number
    types: QuizTypeChoice
    weighted: boolean
    /** 当前筛选的可读摘要，让「范围沿用题库筛选」这件事在弹窗里可见。 */
    scopeLabel: string
    /** 命中可抽总数；未知时传 null，不显示上限提示。 */
    available: number | null
    loading?: boolean
    error?: string | null
  }>(),
  { available: null, loading: false, error: null },
)

const emit = defineEmits<{
  'update:count': [value: number]
  'update:types': [value: QuizTypeChoice]
  'update:weighted': [value: boolean]
  start: []
  close: []
}>()

const TYPE_OPTIONS: { value: QuizTypeChoice; label: string }[] = [
  { value: 'all', label: '全部' },
  { value: 'single_choice', label: '仅单选' },
  { value: 'subjective', label: '仅主观' },
]

const QUICK_COUNTS = [5, 10, 20]

/** 题量夹在 1..200：上限与列表分页上限一致，避免一次抽穿整个题库。 */
function setCount(value: number): void {
  const next = Number.isFinite(value) ? Math.trunc(value) : 1
  emit('update:count', Math.min(200, Math.max(1, next)))
}

function onCountInput(event: Event): void {
  setCount(Number((event.target as HTMLInputElement).value))
}

/** 命中不足的预警：设置时就告诉用户只能抽到多少，而不是开始后才发现。 */
const shortage = computed<string>(() => {
  if (props.available === null || props.available >= props.count) return ''
  return `当前筛选只有 ${props.available} 道题，本轮将按实际数量出`
})
</script>

<template>
  <Teleport to="body">
    <div class="qm-scrim" @click.self="emit('close')">
      <form class="qm-dialog qm-quiz-dialog" role="dialog" aria-modal="true" aria-labelledby="qm-quiz-title" @submit.prevent="emit('start')">
        <div class="qm-dialog-head">
          <h2 id="qm-quiz-title">出题</h2>
          <p class="qm-quiz-lede">按当前筛选抽一轮题，答完即弃，不写入数据库。</p>
        </div>

        <div class="qm-dialog-body">
          <div class="qm-quiz-scope">
            <span class="qm-field-label">抽题范围</span>
            <span class="qm-quiz-scope-value">{{ scopeLabel }}</span>
          </div>

          <div class="qm-field">
            <span class="qm-field-label">题型</span>
            <div class="qm-seg" role="radiogroup" aria-label="出题题型">
              <button
                v-for="item in TYPE_OPTIONS"
                :key="item.value"
                type="button"
                role="radio"
                class="qm-seg-item"
                :class="{ active: types === item.value }"
                :aria-checked="types === item.value"
                @click="emit('update:types', item.value)"
              >{{ item.label }}</button>
            </div>
          </div>

          <div class="qm-field">
            <span class="qm-field-label">题量</span>
            <div class="qm-quiz-count">
              <QmButton icon-only aria-label="减少题量" :disabled="count <= 1" @click="setCount(count - 1)">
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 8h8" /></svg>
              </QmButton>
              <input
                class="qm-input qm-quiz-count-input"
                type="number"
                min="1"
                max="200"
                inputmode="numeric"
                aria-label="题量"
                :value="count"
                @input="onCountInput"
              />
              <QmButton icon-only aria-label="增加题量" :disabled="count >= 200" @click="setCount(count + 1)">
                <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 4v8M4 8h8" /></svg>
              </QmButton>
              <div class="qm-quiz-quick">
                <button
                  v-for="item in QUICK_COUNTS"
                  :key="item"
                  type="button"
                  class="qm-quiz-quick-item"
                  :class="{ active: count === item }"
                  @click="setCount(item)"
                >{{ item }} 题</button>
              </div>
            </div>
          </div>

          <div class="qm-field">
            <span class="qm-field-label">加权</span>
            <div class="qm-quiz-toggle">
              <span class="qm-quiz-toggle-text">
                <strong>按重要性加权</strong>
                <span v-if="weighted">权重 = 1 + 重要性，重要性越低越少抽到，为 0 或负仍有机会</span>
                <span v-else>关闭后全部等概率，重要性不参与抽题</span>
              </span>
              <button
                type="button"
                class="qm-switch"
                role="switch"
                aria-label="按重要性加权"
                :aria-checked="weighted"
                @click="emit('update:weighted', !weighted)"
              ></button>
            </div>
          </div>

          <p v-if="shortage" class="qm-quiz-note">{{ shortage }}</p>
          <p v-if="error" class="qm-field-error">{{ error }}</p>
        </div>

        <div class="qm-dialog-actions">
          <QmButton variant="secondary" size="md" @click="emit('close')">取消</QmButton>
          <QmButton type="submit" variant="primary" size="md" :loading="loading">开始出题</QmButton>
        </div>
      </form>
    </div>
  </Teleport>
</template>
