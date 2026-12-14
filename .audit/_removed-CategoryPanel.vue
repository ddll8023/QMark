<!-- 分类栏：表头「全部文档」与下方系统「暂存箱」构成范围组，分隔线之下为可编辑分类列表（行尾「⋯」由父级渲染菜单），可在窄屏折叠为图标栏。 -->
<script setup lang="ts">
import { computed } from 'vue'
import type { Category } from '../api/types'

const props = withDefaults(
  defineProps<{
    categories?: Category[]
    currentCategoryId?: number | null
    collapsed?: boolean
  }>(),
  { categories: () => [], currentCategoryId: null, collapsed: false },
)

const emit = defineEmits<{
  'select-category': [id: number | null]
  'toggle-collapse': []
  'create-category': []
  'context-menu': [payload: { event: MouseEvent; category: Category }]
}>()

/** 系统暂存箱作为范围入口单独展示，不进入可编辑分类列表。 */
const inbox = computed<Category | undefined>(() => props.categories.find((item) => item.is_system))
const editableCategories = computed<Category[]>(() => props.categories.filter((item) => !item.is_system))
</script>

<template>
  <aside class="qm-cats-col" :class="{ collapsed: props.collapsed }" aria-label="分类导航">
    <div class="qm-collapsed-rail">
      <button type="button" class="qm-btn" aria-label="展开分类" title="展开分类" @click="emit('toggle-collapse')">☰</button>
    </div>

    <div class="qm-panel-head">
      <button
        type="button"
        class="qm-scope"
        :aria-pressed="props.currentCategoryId === null"
        @click="emit('select-category', null)"
      >全部文档</button>
      <span class="qm-list-actions">
        <button type="button" aria-label="新建分类" title="新建分类" @click="emit('create-category')">＋</button>
        <button type="button" aria-label="收起分类" title="收起分类" @click="emit('toggle-collapse')">‹</button>
      </span>
    </div>

    <!-- 暂存箱是系统分类：与「全部文档」同组，承担范围筛选，不参与重命名与删除。 -->
    <button
      v-if="inbox"
      type="button"
      class="qm-scope-item"
      :class="{ active: props.currentCategoryId === inbox.id }"
      :aria-pressed="props.currentCategoryId === inbox.id"
      @click="emit('select-category', inbox.id)"
    >
      <span class="dot" aria-hidden="true"></span>
      <span class="nm">{{ inbox.name }}</span>
    </button>

    <div class="qm-cat-sep" aria-hidden="true"></div>

    <nav class="qm-cats" aria-label="分类列表">
      <div
        v-for="category in editableCategories"
        :key="category.id"
        class="qm-cat-row"
        @contextmenu.prevent="emit('context-menu', { event: $event, category })"
      >
        <button
          type="button"
          class="qm-cat"
          :class="{ active: props.currentCategoryId === category.id }"
          @click="emit('select-category', category.id)"
        >
          <span class="dot" aria-hidden="true"></span>
          <span class="nm">{{ category.name }}</span>
        </button>
        <button
          type="button"
          class="qm-cat-edit-btn"
          :aria-label="`更多操作 ${category.name}`"
          @click="emit('context-menu', { event: $event, category })"
        >⋯</button>
      </div>

      <p v-if="!editableCategories.length" class="qm-cat-empty">还没有分类，点上方 ＋ 新建</p>
    </nav>
  </aside>
</template>
