<!-- 知识库列表页：工作台的前置一层，先选知识库再进入目录；卡片展示文档数与最近更新，行尾「⋯」沿用分类菜单。 -->
<script setup lang="ts">
import { computed } from 'vue'
import { relativeTime } from '../utils/format'
import type { Category } from '../api/types'
import QmButton from './QmButton.vue'

const props = withDefaults(
  defineProps<{
    categories?: Category[]
    busy?: boolean
  }>(),
  { categories: () => [], busy: false },
)

const emit = defineEmits<{
  open: [id: number]
  create: []
  'context-menu': [payload: { event: MouseEvent; category: Category }]
}>()

/** 暂存箱是系统知识库：排在末尾，不挂「⋯」。 */
const ordered = computed<Category[]>(() => {
  const normal = props.categories.filter((item) => !item.is_system)
  const system = props.categories.filter((item) => item.is_system)
  return [...normal, ...system]
})

const totalDocs = computed<number>(() =>
  props.categories.reduce((sum, item) => sum + (item.doc_count || 0), 0),
)

function updatedLabel(category: Category): string {
  return category.last_updated_at ? `${relativeTime(category.last_updated_at)}更新` : '暂无文档'
}
</script>

<template>
  <div class="qm-libs" aria-label="知识库列表">
    <div class="qm-libs-inner">
      <div class="qm-libs-head">
        <h1>我的知识库</h1>
        <span class="qm-libs-count">{{ props.categories.length }} 个 · {{ totalDocs }} 篇</span>
        <QmButton
          variant="primary"
          :disabled="props.busy"
          aria-label="新建知识库"
          @click="emit('create')"
        >新建知识库</QmButton>
      </div>
      <p class="qm-libs-sub">先选知识库，再进入目录。知识库内的层级交给目录：分组负责再分一层，文档承载正文。</p>

      <div v-if="ordered.length" class="qm-lib-grid">
        <div v-for="category in ordered" :key="category.id" class="qm-lib-card">
          <button type="button" class="qm-lib-open" @click="emit('open', category.id)">
            <span class="qm-lib-mark" aria-hidden="true">{{ category.name.slice(0, 1) }}</span>
            <span class="qm-lib-body">
              <span class="qm-lib-name">{{ category.name }}</span>
              <span class="qm-lib-meta">
                <span>{{ category.doc_count }} 篇</span>
                <span class="sep" aria-hidden="true">·</span>
                <span>{{ updatedLabel(category) }}</span>
              </span>
            </span>
          </button>
          <button
            v-if="!category.is_system"
            type="button"
            class="qm-lib-more"
            :aria-label="`更多操作 ${category.name}`"
            @click="emit('context-menu', { event: $event, category })"
          >⋯</button>
          <span v-else class="qm-lib-tag">系统</span>
        </div>
      </div>
      <p v-else class="qm-empty">还没有知识库，点「新建知识库」开始</p>
    </div>
  </div>
</template>
