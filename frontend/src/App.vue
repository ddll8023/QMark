<!-- 应用根组件：渲染知识库工作台，并挂载全局确认框与轻提示。 -->
<script setup lang="ts">
import ConfirmDialog from './components/ConfirmDialog.vue'
import ToastStack from './components/ToastStack.vue'
import LibraryView from './views/LibraryView.vue'
</script>

<template>
  <div class="qm-app">
    <LibraryView />

    <ConfirmDialog />
    <ToastStack />
  </div>
</template>
