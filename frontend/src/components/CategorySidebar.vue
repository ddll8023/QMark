<!-- 左栏：单级分类与文档列表，提供折叠与新建/导入入口。 -->
<script setup>
import { formatWords, relativeTime } from '../utils/format.js'

const props = defineProps({
  categories: { type: Array, default: () => [] },
  documents: { type: Array, default: () => [] },
  currentCategoryId: { type: Number, default: null },
  currentDocumentId: { type: Number, default: null },
  collapsed: { type: Boolean, default: false },
})
const emit = defineEmits(['select-category', 'select-document', 'toggle-collapse', 'create', 'import'])
</script>

<template>
  <aside class="qm-left" :class="{ collapsed: props.collapsed }" aria-label="知识库导航">
    <div class="qm-collapsed-rail">
      <button type="button" class="qm-btn" aria-label="展开侧栏" @click="emit('toggle-collapse')">☰</button>
    </div>

    <div class="qm-panel-head">
      <span>分类</span>
      <button type="button" aria-label="收起侧栏" title="收起侧栏" @click="emit('toggle-collapse')">‹</button>
    </div>
    <nav class="qm-cats" aria-label="分类列表">
      <button
        type="button"
        class="qm-cat"
        :class="{ active: props.currentCategoryId === null }"
        @click="emit('select-category', null)"
      >
        <span class="dot" aria-hidden="true"></span>全部文档
      </button>
      <button
        v-for="category in props.categories"
        :key="category.id"
        type="button"
        class="qm-cat"
        :class="{ active: props.currentCategoryId === category.id }"
        @click="emit('select-category', category.id)"
      >
        <span class="dot" aria-hidden="true"></span>{{ category.name }}
      </button>
    </nav>

    <div class="qm-sep"></div>
    <div class="qm-panel-head">
      <span>文档</span>
      <span>
        <button type="button" aria-label="导入 Markdown 文件" title="导入 .md" @click="emit('import')">↥</button>
        <button type="button" aria-label="新建文档" title="新建文档" @click="emit('create')">＋</button>
      </span>
    </div>
    <div class="qm-docs" role="list" aria-label="文档列表">
      <button
        v-for="doc in props.documents"
        :key="doc.id"
        type="button"
        role="listitem"
        class="qm-doc"
        :class="{ active: props.currentDocumentId === doc.id }"
        @click="emit('select-document', doc.id)"
      >
        <span class="qm-doc-title">{{ doc.title }}</span>
        <span v-if="doc.excerpt" class="qm-doc-excerpt">{{ doc.excerpt }}</span>
        <span class="qm-doc-meta">
          <span>{{ relativeTime(doc.updated_at) }}</span>
          <span class="sep" aria-hidden="true">·</span>
          <span>{{ formatWords(doc.word_count) }}</span>
          <template v-if="doc.section_count">
            <span class="sep" aria-hidden="true">·</span>
            <span>{{ doc.section_count }} 节</span>
          </template>
        </span>
      </button>
      <p v-if="!props.documents.length" class="qm-empty">该分类下暂无文档</p>
    </div>
  </aside>
</template>
