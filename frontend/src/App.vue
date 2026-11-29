<!-- 应用根组件：一级导航在知识库与管理视图间切换，并挂载全局确认框与轻提示。 -->
<script setup>
import { nextTick, ref } from 'vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import ToastStack from './components/ToastStack.vue'
import LibraryView from './views/LibraryView.vue'
import ManageView from './views/ManageView.vue'

const view = ref('library')
const libraryRef = ref(null)

/** 切换视图；回到知识库时刷新列表，避免管理页的改动在侧栏中滞后。 */
async function switchView(next) {
  if (next === 'library' && view.value !== 'library') {
    await libraryRef.value?.refresh()
  }
  view.value = next
}

/** 从管理页打开某篇文档：先切回知识库视图，再交给其切换护栏处理未保存草稿。 */
async function openDocument(id) {
  view.value = 'library'
  await nextTick()
  await libraryRef.value?.openDocument(id)
}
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

      <nav class="qm-nav" aria-label="主导航">
        <button
          type="button"
          :class="{ active: view === 'library' }"
          :aria-current="view === 'library' ? 'page' : undefined"
          @click="switchView('library')"
        >知识库</button>
        <button
          type="button"
          class="is-disabled"
          disabled
          title="题库在下一阶段实现"
          aria-label="题库，下一阶段开放"
        >题库</button>
        <button
          type="button"
          :class="{ active: view === 'manage' }"
          :aria-current="view === 'manage' ? 'page' : undefined"
          @click="switchView('manage')"
        >管理</button>
      </nav>

      <span class="qm-spacer"></span>
      <span class="qm-topbar-note">本地单机存储</span>
    </header>

    <LibraryView v-show="view === 'library'" :active="view === 'library'" ref="libraryRef" />
    <ManageView v-if="view === 'manage'" @open-document="openDocument" />

    <ConfirmDialog />
    <ToastStack />
  </div>
</template>
