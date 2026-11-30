<!-- 应用根组件：渲染知识库工作台，并挂载全局确认框与轻提示。 -->
<script setup lang="ts">
import ConfirmDialog from './components/ConfirmDialog.vue'
import ToastStack from './components/ToastStack.vue'
import LibraryView from './views/LibraryView.vue'
</script>

<template>
  <div class="qm-app">
    <header class="qm-topbar">
      <div class="qm-brand">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
          <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
        </svg>
        QMark
      </div>

      <span class="qm-spacer"></span>
      <span class="qm-topbar-note">本地单机存储</span>
    </header>

    <LibraryView />

    <ConfirmDialog />
    <ToastStack />
  </div>
</template>
