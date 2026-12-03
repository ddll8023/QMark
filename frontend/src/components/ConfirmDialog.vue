<!-- 全局确认对话框：仅用于不可逆操作，默认焦点落在取消，Esc 与遮罩点击等同取消。 -->
<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { confirmState, resolveConfirm } from '../composables/useConfirm'
import QmButton from './QmButton.vue'

const cancelRef = ref<InstanceType<typeof QmButton> | null>(null)

function cancel(): void {
  resolveConfirm(false)
}

function confirm(): void {
  resolveConfirm(true)
}

function onKeydown(event: KeyboardEvent): void {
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
    <div v-if="confirmState.open" class="qm-scrim qm-scrim-confirm" @click.self="cancel">
      <div class="qm-dialog" role="dialog" aria-modal="true" aria-labelledby="qm-dialog-title">
        <div class="qm-dialog-head">
          <h2 id="qm-dialog-title">{{ confirmState.title }}</h2>
        </div>
        <div class="qm-dialog-body">
          <p v-if="confirmState.description">{{ confirmState.description }}</p>
          <p v-if="confirmState.detail" class="qm-dialog-detail">{{ confirmState.detail }}</p>
        </div>
        <div class="qm-dialog-actions">
          <QmButton ref="cancelRef" variant="secondary" size="md" @click="cancel">取消</QmButton>
          <QmButton :variant="confirmState.danger ? 'danger-solid' : 'primary'" size="md" @click="confirm">
            {{ confirmState.confirmLabel }}
          </QmButton>
        </div>
      </div>
    </div>
  </Teleport>
</template>
