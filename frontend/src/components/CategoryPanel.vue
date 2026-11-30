<!-- 分类栏：表头「全部文档」范围入口与新建入口，下方为分类列表（行尾「⋯」由父级渲染菜单），可在窄屏折叠为图标栏。 -->
<script setup lang="ts">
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

    <div class="qm-cat-sep" aria-hidden="true"></div>

    <nav class="qm-cats" aria-label="分类列表">
      <div
        v-for="category in props.categories"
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

      <p v-if="!props.categories.length" class="qm-cat-empty">还没有分类，点上方 ＋ 新建</p>
    </nav>
  </aside>
</template>
