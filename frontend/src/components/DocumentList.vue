<!-- 列表栏：当前范围（全部 / 未分类 / 某分类）下的文档，表头「＋」展开新建与导入入口；列表项展示摘要与元信息，行尾「⋯」触发菜单；空态文案由范围决定。 -->
<script setup lang="ts">
import { formatWords, relativeTime } from '../utils/format'
import type { DocumentSummary } from '../api/types'

const props = withDefaults(
  defineProps<{
    documents?: DocumentSummary[]
    currentDocumentId?: number | null
    categoryName?: string
    busy?: boolean
    /** 空态文案：范围（全部 / 未分类 / 某分类）不同，措辞由调用方给出。 */
    emptyHint?: string
  }>(),
  { documents: () => [], currentDocumentId: null, categoryName: '全部文档', busy: false, emptyHint: '该分类下暂无文档，可将 .md 文件拖入导入' },
)

const emit = defineEmits<{
  'select-document': [id: number]
  'create-menu': [event: MouseEvent]
  'context-menu': [payload: { event: MouseEvent; doc: DocumentSummary }]
}>()
</script>

<template>
  <aside class="qm-list-col" aria-label="文档列表">
    <div class="qm-panel-head">
      <span class="qm-list-scope" :title="props.categoryName">{{ props.categoryName }}</span>
      <span class="qm-list-actions">
        <span class="qm-list-count">{{ props.documents.length }}</span>
        <button type="button" :disabled="props.busy" aria-haspopup="menu" aria-label="新建或导入" title="新建或导入" @click="emit('create-menu', $event)">＋</button>
      </span>
    </div>

    <div class="qm-docs" role="list" aria-label="文档列表">
      <div
        v-for="doc in props.documents"
        :key="doc.id"
        class="qm-doc-row"
        role="listitem"
        @contextmenu.prevent="emit('context-menu', { event: $event, doc })"
      >
        <button
          type="button"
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
        <button
          type="button"
          class="qm-doc-more"
          :aria-label="`更多操作 ${doc.title}`"
          @click="emit('context-menu', { event: $event, doc })"
        >⋯</button>
      </div>
      <p v-if="!props.documents.length" class="qm-empty">{{ props.emptyHint }}</p>
    </div>
  </aside>
</template>
