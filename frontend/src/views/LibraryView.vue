<!-- 知识库视图：分类与文档导航、正文编辑预览与大纲，切换文档前拦截未保存改动。 -->
<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import CategorySidebar from '../components/CategorySidebar.vue'
import DocumentEditor from '../components/DocumentEditor.vue'
import HistoryPanel from '../components/HistoryPanel.vue'
import OutlinePanel from '../components/OutlinePanel.vue'
import { requestConfirm } from '../composables/useConfirm.js'
import { pushToast } from '../composables/useToast.js'
import { useLibrary } from '../composables/useLibrary.js'
import { formatWords, relativeTime } from '../utils/format.js'

const lib = useLibrary()
const {
  categories,
  documents,
  currentCategoryId,
  currentDocument,
  draft,
  title,
  activeAnchor,
  status,
  error,
  saving,
  dirty,
  categoryName,
  revisions,
  revisionsLoading,
  revisionError,
  appliedRevisionId,
} = lib

const mode = ref('edit')
const rightTab = ref('outline')
const sidebarCollapsed = ref(false)
const fileInput = ref(null)

const saveLabel = computed(() => {
  if (saving.value) return '保存中…'
  return dirty.value ? '有未保存修改' : '已保存'
})

async function loadInitial() {
  await lib.loadCategories()
  await lib.loadDocuments()
  if (documents.value.length) await lib.selectDocument(documents.value[0].id)
}

/** 切换文档或分类前，若存在未保存改动则先询问。 */
async function guardDiscard() {
  if (!dirty.value) return true
  return requestConfirm({
    title: '放弃未保存的修改？',
    description: `「${title.value}」有改动尚未保存。选择“取消”可留在当前文档并按 ⌘S 保存。`,
    confirmLabel: '放弃修改',
    danger: true,
  })
}

async function pickDocument(id) {
  if (id === currentDocument.value?.id) return
  if (!(await guardDiscard())) return
  await lib.selectDocument(id)
}

async function pickCategory(id) {
  if (!(await guardDiscard())) return
  currentDocument.value = null
  draft.value = ''
  title.value = ''
  await lib.loadDocuments(id)
  if (documents.value.length) await lib.selectDocument(documents.value[0].id)
}

async function save() {
  const ok = await lib.saveDocument()
  if (ok) pushToast({ message: '已保存', duration: 2200 })
}

/** 切到历史面板并拉取列表，每次打开都重取，避免看到过期的版本集合。 */
function openHistory() {
  if (!currentDocument.value) return
  rightTab.value = 'history'
  lib.loadRevisions()
}

/** 载入历史版本会替换编辑器正文，先对未保存改动求确认。 */
async function selectRevision(id) {
  if (dirty.value) {
    const ok = await requestConfirm({
      title: '覆盖未保存的修改？',
      description: '载入历史版本会替换编辑器里的正文，当前未保存的改动将丢失。',
      confirmLabel: '载入版本',
      danger: true,
    })
    if (!ok) return
  }
  if (!(await lib.applyRevision(id))) return
  mode.value = 'edit'
  pushToast({ message: '已载入历史版本，保存后生效', duration: 2600 })
}

async function createDocument() {
  if (!(await guardDiscard())) return
  const created = await lib.createNewDocument()
  if (created) mode.value = 'edit'
}

function triggerImport() {
  fileInput.value?.click()
}

async function onFileChange(event) {
  const file = event.target.files?.[0]
  if (file) {
    if (!(await guardDiscard())) {
      event.target.value = ''
      return
    }
    await lib.importFile(file)
  }
  event.target.value = ''
}

// 历史面板打开时，切换文档后需要按新文档重新拉取版本列表。
watch(
  () => currentDocument.value?.id,
  (id) => {
    if (id && rightTab.value === 'history') lib.loadRevisions()
  },
)

// 点击大纲触发的平滑滚动期间，滚动观测会经过中间章节，短暂锁定避免高亮跳变。
let scrollLockUntil = 0

async function navigate(anchor) {
  scrollLockUntil = Date.now() + 600
  await lib.setActiveAnchor(anchor)
}

/** 预览滚动同步大纲高亮。 */
async function syncVisibleAnchor(anchor) {
  if (!anchor || Date.now() < scrollLockUntil) return
  if (anchor === activeAnchor.value) return
  await lib.setActiveAnchor(anchor)
}

function onKeydown(event) {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    if (currentDocument.value && !saving.value) save()
  }
}

function onBeforeUnload(event) {
  if (!dirty.value) return
  event.preventDefault()
  event.returnValue = ''
}

onMounted(() => {
  loadInitial()
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('beforeunload', onBeforeUnload)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('beforeunload', onBeforeUnload)
})
</script>

<template>
  <div class="qm-workspace">
    <CategorySidebar
      :categories="categories"
      :documents="documents"
      :current-category-id="currentCategoryId"
      :current-document-id="currentDocument?.id ?? null"
      :collapsed="sidebarCollapsed"
      @select-category="pickCategory"
      @select-document="pickDocument"
      @toggle-collapse="sidebarCollapsed = !sidebarCollapsed"
      @create="createDocument"
      @import="triggerImport"
    />

    <main class="qm-main">
      <div class="qm-toolbar">
        <div class="qm-modes" role="group" aria-label="阅读编辑切换">
          <button type="button" class="qm-mode" :class="{ active: mode === 'edit' }" :aria-pressed="mode === 'edit'" @click="mode = 'edit'">编辑</button>
          <button type="button" class="qm-mode" :class="{ active: mode === 'preview' }" :aria-pressed="mode === 'preview'" @click="mode = 'preview'">预览</button>
        </div>
        <span class="qm-spacer"></span>
        <span v-if="error" class="qm-error-inline" role="alert">{{ error }}</span>
        <span v-else class="qm-save-state" :data-state="saving ? 'saving' : dirty ? 'dirty' : 'saved'">{{ saveLabel }}</span>
        <button type="button" class="qm-btn" :disabled="!currentDocument" :class="{ 'is-on': rightTab === 'history' }" @click="openHistory">历史</button>
        <button type="button" class="qm-btn" :disabled="saving" @click="triggerImport">导入 .md</button>
        <button type="button" class="qm-btn" :disabled="saving" @click="createDocument">新建文档</button>
        <button type="button" class="qm-btn primary" :disabled="saving || !currentDocument" @click="save">保存</button>
        <input ref="fileInput" type="file" accept=".md" class="qm-sr-only" aria-label="选择 Markdown 文件" @change="onFileChange" />
      </div>

      <div v-if="currentDocument" class="qm-doc-head">
        <input v-model="title" class="qm-doc-title-input" aria-label="文档标题" spellcheck="false" />
        <p class="qm-doc-meta">
          <span>{{ categoryName }}</span>
          <span>{{ relativeTime(currentDocument.updated_at) }}更新</span>
          <span>{{ formatWords(currentDocument.word_count) }}</span>
          <span>{{ currentDocument.headings?.length || 0 }} 节</span>
        </p>
      </div>

      <DocumentEditor
        v-if="currentDocument"
        v-model="draft"
        :headings="currentDocument.headings || []"
        :mode="mode"
        @navigate="navigate"
        @visible-anchor="syncVisibleAnchor"
      />
      <p v-else-if="status === 'loading'" class="qm-empty">加载中…</p>
      <p v-else class="qm-empty">选择或新建一篇文档开始</p>
    </main>

    <aside class="qm-right" aria-label="文档大纲与历史版本">
      <div class="qm-right-head">
        <div class="qm-seg" role="group" aria-label="右栏切换">
          <button type="button" :aria-pressed="rightTab === 'outline'" @click="rightTab = 'outline'">大纲</button>
          <button type="button" :aria-pressed="rightTab === 'history'" :disabled="!currentDocument" @click="openHistory">历史</button>
        </div>
        <span v-if="rightTab === 'history' && revisions.length" class="qm-right-count">{{ revisions.length }}</span>
      </div>
      <OutlinePanel
        v-if="rightTab === 'outline'"
        :headings="currentDocument?.headings || []"
        :active-anchor="activeAnchor"
        @navigate="navigate"
      />
      <HistoryPanel
        v-else
        :revisions="revisions"
        :loading="revisionsLoading"
        :error="revisionError"
        :applied-id="appliedRevisionId"
        @select="selectRevision"
        @retry="lib.loadRevisions()"
      />
    </aside>
  </div>
</template>
