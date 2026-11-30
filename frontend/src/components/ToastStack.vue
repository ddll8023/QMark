<!-- 轻提示堆栈：展示操作回执，含撤销按钮时悬停暂停倒计时。 -->
<script setup lang="ts">
import {
  pauseToast,
  removeToast,
  resumeToast,
  runToastAction,
  toasts,
} from '../composables/useToast'
import type { ToastItem } from '../composables/useToast'

function onEnter(toast: ToastItem): void {
  if (toast.actionLabel) pauseToast(toast.id)
}

function onLeave(toast: ToastItem): void {
  if (toast.actionLabel) resumeToast(toast.id)
}
</script>

<template>
  <Teleport to="body">
    <div class="qm-toasts" role="status" aria-live="polite">
      <div
        v-for="toast in toasts"
        :key="toast.id"
        class="qm-toast"
        @mouseenter="onEnter(toast)"
        @mouseleave="onLeave(toast)"
      >
        <span class="qm-toast-text">{{ toast.message }}</span>
        <button
          v-if="toast.actionLabel"
          type="button"
          class="qm-toast-action"
          @click="runToastAction(toast)"
        >{{ toast.actionLabel }}</button>
        <button type="button" class="qm-toast-close" aria-label="关闭提示" @click="removeToast(toast.id)">×</button>
      </div>
    </div>
  </Teleport>
</template>
