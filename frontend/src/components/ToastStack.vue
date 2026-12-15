<!-- 轻提示堆栈：展示操作回执，悬停或键盘聚焦时暂停倒计时（按剩余时长续计）。 -->
<script setup lang="ts">
import {
  pauseToast,
  removeToast,
  resumeToast,
  runToastAction,
  toasts,
} from '../composables/useToast'
import type { ToastItem } from '../composables/useToast'

function onPause(toast: ToastItem): void {
  pauseToast(toast.id)
}

/** 失焦/移出时若焦点仍在同一条提示内（例如在操作与关闭按钮间切换）不恢复计时。 */
function onResume(toast: ToastItem, event: Event): void {
  const root = event.currentTarget as HTMLElement | null
  const next = (event as FocusEvent).relatedTarget as Node | null
  if (root && next && root.contains(next)) return
  resumeToast(toast.id)
}
</script>

<template>
  <Teleport to="body">
    <div class="qm-toasts" role="status" aria-live="polite">
      <div
        v-for="toast in toasts"
        :key="toast.id"
        class="qm-toast"
        @mouseenter="onPause(toast)"
        @mouseleave="onResume(toast, $event)"
        @focusin="onPause(toast)"
        @focusout="onResume(toast, $event)"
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
