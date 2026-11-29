<!-- 应用根组件：三栏工作台，承载分类/文档/大纲/关联题目的组装与状态提示。 -->
<script setup>
import { onMounted, ref } from 'vue'
import CategorySidebar from './components/CategorySidebar.vue'
import DocumentEditor from './components/DocumentEditor.vue'
import InspectorPanel from './components/InspectorPanel.vue'
import { useWorkspace } from './composables/useWorkspace.js'

const workspace = useWorkspace()
const mode = ref('edit')
const sidebarCollapsed = ref(false)
const fileInput = ref(null)

const doc = () => workspace.currentDocument.value

onMounted(async () => {
  await workspace.loadCategories()
  await workspace.loadDocuments()
  if (workspace.documents.value.length) {
    await workspace.selectDocument(workspace.documents.value[0].id)
  }
})

async function selectCategory(id) {
  await workspace.loadDocuments(id)
  workspace.currentDocument.value = null
  workspace.draft.value = ''
  workspace.questions.value = []
}

function triggerImport() {
  fileInput.value?.click()
}

async function onFileChange(event) {
  const file = event.target.files?.[0]
  if (file) await workspace.importFile(file)
  event.target.value = ''
}

async function navigate(anchor) {
  await workspace.setActiveAnchor(anchor)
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
      <span v-if="doc()" class="qm-crumb">文档 /</span>
      <span v-if="doc()" class="qm-doc-title">{{ doc().title }}</span>
      <span class="qm-spacer"></span>
      <span v-if="workspace.error.value" class="qm-error" role="alert">{{ workspace.error.value }}</span>
      <span v-else-if="workspace.status.value === 'loading'" class="qm-crumb" role="status">加载中…</span>
      <button type="button" class="qm-btn" :disabled="workspace.saving.value" @click="triggerImport">导入 .md</button>
      <button type="button" class="qm-btn primary" :disabled="workspace.saving.value" @click="workspace.createNewDocument()">新建文档</button>
      <button type="button" class="qm-btn" :disabled="workspace.saving.value || !doc()" @click="workspace.saveDocument()">保存</button>
      <input ref="fileInput" type="file" accept=".md" class="qm-sr-only" aria-label="选择 Markdown 文件" @change="onFileChange" />
    </header>

    <div class="qm-workspace">
      <CategorySidebar
        :categories="workspace.categories.value"
        :documents="workspace.documents.value"
        :current-category-id="workspace.currentCategoryId.value"
        :current-document-id="doc()?.id ?? null"
        :collapsed="sidebarCollapsed"
        @select-category="selectCategory"
        @select-document="workspace.selectDocument"
        @toggle-collapse="sidebarCollapsed = !sidebarCollapsed"
        @create="workspace.createNewDocument()"
        @import="triggerImport"
      />

      <main class="qm-main">
        <div class="qm-modes" role="group" aria-label="阅读编辑切换">
          <button type="button" class="qm-mode" :class="{ active: mode === 'edit' }" :aria-pressed="mode === 'edit'" @click="mode = 'edit'">编辑</button>
          <button type="button" class="qm-mode" :class="{ active: mode === 'preview' }" :aria-pressed="mode === 'preview'" @click="mode = 'preview'">预览</button>
        </div>
        <DocumentEditor
          v-if="doc()"
          v-model="workspace.draft.value"
          :headings="doc().headings || []"
          :mode="mode"
          @navigate="navigate"
        />
        <p v-else class="qm-empty">选择或新建一篇文档开始</p>
      </main>

      <InspectorPanel
        :headings="doc()?.headings || []"
        :active-anchor="workspace.activeAnchor.value"
        :questions="workspace.questions.value"
        :scope="workspace.questionScope.value"
        @navigate="navigate"
        @scope-change="workspace.setQuestionScope"
      />
    </div>
  </div>
</template>
