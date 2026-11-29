<!-- 全局确认对话框：仅用于不可逆操作，默认焦点落在取消，Esc 与遮罩点击等同取消。 -->
<script setup>
import { nextTick, ref, watch } from 'vue'
import { confirmState, resolveConfirm } from '../composables/useConfirm.js'

const cancelRef = ref(null)

function cancel() {
  resolveConfirm(false)
}

function confirm() {
  resolveConfirm(true)
}

function onKeydown(event) {
  if (event.key === 'Escape') cancel()
}

watch(
  () => confirmState.open,
  async (isOpen) => {
    if (isOpen) {
      await nextTick()
      cancelRef.value?.focus()
      document.addEventListener('keydown', onKeydown)
    } else {
      document.removeEventListener('keydown', onKeydown)
    }
  },
)
</script>

<template>
  <Teleport to="body">
    <div v-if="confirmState.open" class="qm-scrim" @click.self="cancel">
      <div class="qm-dialog" role="dialog" aria-modal="true" aria-labelledby="qm-dialog-title">
        <h2 id="qm-dialog-title">{{ confirmState.title }}</h2>
        <p v-if="confirmState.description">{{ confirmState.description }}</p>
        <p v-if="confirmState.detail" class="qm-dialog-detail">{{ confirmState.detail }}</p>
        <div class="qm-dialog-actions">
          <button ref="cancelRef" type="button" class="qm-btn" @click="cancel">取消</button>
          <button
            type="button"
            class="qm-btn"
            :class="confirmState.danger ? 'danger-solid' : 'primary'"
            @click="confirm"
          >{{ confirmState.confirmLabel }}</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
