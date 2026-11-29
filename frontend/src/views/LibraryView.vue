<!-- 知识库视图：分类与文档导航、正文编辑预览、大纲与关联题目，切换文档前拦截未保存改动。 -->
<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import CategorySidebar from '../components/CategorySidebar.vue'
import DocumentEditor from '../components/DocumentEditor.vue'
import InspectorPanel from '../components/InspectorPanel.vue'
import { requestConfirm } from '../composables/useConfirm.js'
import { pushToast } from '../composables/useToast.js'
import { useLibrary } from '../composables/useLibrary.js'

const props = defineProps({
  active: { type: Boolean, default: true },
})

const lib = useLibrary()
const {
  categories,
  documents,
  currentCategoryId,
  currentDocument,
  draft,
  title,
  questions,
  questionScope,
  activeAnchor,
  status,
  error,
  saving,
  dirty,
  categoryName,
} = lib

const mode = ref('edit')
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
  questions.value = []
  await lib.loadDocuments(id)
  if (documents.value.length) await lib.selectDocument(documents.value[0].id)
}

async function save() {
  const ok = await lib.saveDocument()
  if (ok) pushToast({ message: '已保存', duration: 2200 })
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

// 点击大纲触发的平滑滚动期间，滚动观测会经过中间章节，短暂锁定避免高亮跳变。
let scrollLockUntil = 0
let questionReloadTimer = 0

async function navigate(anchor) {
  scrollLockUntil = Date.now() + 600
  await lib.setActiveAnchor(anchor)
}

/**
 * 预览滚动同步大纲高亮。章节筛选下滚动会连续改变当前章节，
 * 因此先只改高亮，停稳后再拉一次题目，避免滚动过程中反复请求。
 */
async function syncVisibleAnchor(anchor) {
  if (!anchor || Date.now() < scrollLockUntil) return
  if (anchor === activeAnchor.value) return
  await lib.setActiveAnchor(anchor, { loadQuestions: false })
  if (questionScope.value === 'section') {
    clearTimeout(questionReloadTimer)
    questionReloadTimer = setTimeout(() => lib.loadQuestions(), 350)
  }
}

function onKeydown(event) {
  if (!props.active) return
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
  clearTimeout(questionReloadTimer)
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('beforeunload', onBeforeUnload)
})

/** 从管理视图返回时刷新列表：当前文档若已被删除或移入回收站，则回到空态。 */
async function refresh() {
  await lib.loadCategories()
  await lib.loadDocuments(currentCategoryId.value)
  if (currentDocument.value && !documents.value.some((item) => item.id === currentDocument.value.id)) {
    currentDocument.value = null
    draft.value = ''
    title.value = ''
    questions.value = []
  }
}

/** 由外部（管理视图）打开指定文档：切到全部文档并刷新分类，确保侧栏能定位到它。 */
async function openFromOutside(id) {
  if (!(await guardDiscard())) return
  await lib.loadCategories()
  await lib.loadDocuments(null)
  await lib.selectDocument(id)
}

defineExpose({ openDocument: openFromOutside, reload: loadInitial, refresh })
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
        <button type="button" class="qm-btn" :disabled="saving" @click="triggerImport">导入 .md</button>
        <button type="button" class="qm-btn" :disabled="saving" @click="createDocument">新建文档</button>
        <button type="button" class="qm-btn primary" :disabled="saving || !currentDocument" @click="save">保存</button>
        <input ref="fileInput" type="file" accept=".md" class="qm-sr-only" aria-label="选择 Markdown 文件" @change="onFileChange" />
      </div>

      <div v-if="currentDocument" class="qm-doc-head">
        <input v-model="title" class="qm-doc-title-input" aria-label="文档标题" spellcheck="false" />
        <p class="qm-doc-meta">
          <span>{{ categoryName }}</span>
          <span>{{ currentDocument.headings?.length || 0 }} 节</span>
          <span>{{ currentDocument.question_count || 0 }} 道关联题</span>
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

    <InspectorPanel
      :headings="currentDocument?.headings || []"
      :active-anchor="activeAnchor"
      :questions="questions"
      :scope="questionScope"
      @navigate="navigate"
      @scope-change="lib.setQuestionScope"
    />
  </div>
</template>
