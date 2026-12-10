<!-- 导出 Markdown 弹窗：只承载「保留章节锚点」一项选择，正文与文件名由父级提供。 -->
<script setup lang="ts">
import { ref, watch } from 'vue'
import QmButton from './QmButton.vue'

const props = defineProps<{
  open: boolean
  /** 即将写入磁盘的文件名，仅用于在弹窗里如实预告。 */
  filename: string
}>()

const emit = defineEmits<{ close: []; confirm: [keepAnchors: boolean] }>()

/** 默认剔除锚点：导出多是给外部工具读，只有要导回 QMark 时才需要它。 */
const keepAnchors = ref(false)

// 每次打开都回到默认，不把上一次的选择留给下次
watch(
  () => props.open,
  (open) => {
    if (open) keepAnchors.value = false
  },
)
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim" @mousedown.self="emit('close')">
      <form
        class="qm-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-export-dialog-title"
        @submit.prevent="emit('confirm', keepAnchors)"
        @keydown.esc.stop="emit('close')"
      >
        <div class="qm-dialog-head">
          <h2 id="qm-export-dialog-title">导出 Markdown</h2>
        </div>
        <div class="qm-dialog-body">
          <p class="qm-export-hint">导出为 {{ props.filename }}，内容取当前编辑区，未保存的改动一并导出。</p>
          <div class="qm-export-option">
            <div class="qm-export-option-text">
              <strong>保留章节锚点</strong>
              <span v-if="keepAnchors">锚点随文件导出，导回 QMark 时章节身份与题目关联可恢复</span>
              <span v-else>导回 QMark 会重新生成锚点，原有题目关联失效</span>
            </div>
            <button
              type="button"
              class="qm-switch"
              role="switch"
              aria-label="保留章节锚点"
              :aria-checked="keepAnchors"
              @click="keepAnchors = !keepAnchors"
            ></button>
          </div>
        </div>
        <div class="qm-dialog-actions">
          <QmButton variant="secondary" size="md" @click="emit('close')">取消</QmButton>
          <QmButton type="submit" variant="primary" size="md">导出</QmButton>
        </div>
      </form>
    </div>
  </Teleport>
</template>
