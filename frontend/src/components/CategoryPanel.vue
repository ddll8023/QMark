<!-- 管理页分类列：全部与未分类入口、行内重命名、上移下移与删除，计数随文档变化。 -->
<script setup>
import { nextTick, ref } from 'vue'
import ActionMenu from './ActionMenu.vue'
import { useActionMenu } from '../composables/useActionMenu.js'

const props = defineProps({
  categories: { type: Array, default: () => [] },
  counts: { type: Object, default: () => ({ total: 0, uncategorized: 0, byCategory: {} }) },
  scope: { type: [String, Number], default: 'all' },
})
const emit = defineEmits(['select', 'create', 'rename', 'remove', 'move'])

const actionMenu = useActionMenu()
const menuOpen = actionMenu.open
const menuAnchor = actionMenu.anchor
const menuItems = actionMenu.items

const creating = ref(false)
const createValue = ref('')
const createInput = ref(null)
const editingId = ref(null)
const editingValue = ref('')
const editInput = ref(null)

function setEditInput(element) {
  if (element) editInput.value = element
}

function isActive(value) {
  return String(props.scope) === String(value)
}

function countOf(id) {
  return props.counts.byCategory?.[id] || 0
}

async function startCreate() {
  creating.value = true
  createValue.value = ''
  await nextTick()
  createInput.value?.focus()
}

function commitCreate() {
  if (!creating.value) return
  const name = createValue.value.trim()
  creating.value = false
  if (name) emit('create', name)
}

async function startRename(category) {
  actionMenu.close()
  editingId.value = category.id
  editingValue.value = category.name
  await nextTick()
  editInput.value?.focus()
  editInput.value?.select()
}

function commitRename() {
  if (editingId.value === null) return
  const id = editingId.value
  const name = editingValue.value.trim()
  editingId.value = null
  if (name) emit('rename', { id, name })
}

function openRowMenu(event, category) {
  actionMenu.toggle(
    event,
    [
      { key: 'rename', label: '重命名' },
      { key: 'sep', separator: true },
      { key: 'remove', label: '删除分类', danger: true },
    ],
    category,
  )
}

function onMenuSelect(key) {
  const category = actionMenu.context.value
  actionMenu.close()
  if (!category) return
  if (key === 'rename') startRename(category)
  if (key === 'remove') emit('remove', category)
}
</script>

<template>
  <aside class="qm-admin-side" aria-label="分类管理">
    <div class="qm-admin-side-head">
      <span>分类</span>
    </div>

    <div class="qm-admin-cats">
      <div
        class="qm-cat-row"
        :class="{ active: isActive('all') }"
        role="button"
        tabindex="0"
        @click="emit('select', 'all')"
        @keydown.enter.prevent="emit('select', 'all')"
        @keydown.space.prevent="emit('select', 'all')"
      >
        <span class="dot"></span>
        <span class="label">全部文档</span>
        <span class="n">{{ props.counts.total }}</span>
      </div>

      <div
        class="qm-cat-row"
        :class="{ active: isActive('uncategorized') }"
        role="button"
        tabindex="0"
        @click="emit('select', 'uncategorized')"
        @keydown.enter.prevent="emit('select', 'uncategorized')"
        @keydown.space.prevent="emit('select', 'uncategorized')"
      >
        <span class="dot"></span>
        <span class="label">未分类</span>
        <span class="n">{{ props.counts.uncategorized }}</span>
      </div>

      <div class="qm-admin-sep"></div>

      <div
        v-for="(category, index) in props.categories"
        :key="category.id"
        class="qm-cat-row"
        :class="{ active: isActive(category.id) }"
        role="button"
        tabindex="0"
        @click="emit('select', category.id)"
        @keydown.enter.prevent="emit('select', category.id)"
        @keydown.space.prevent="emit('select', category.id)"
      >
        <span class="dot"></span>
        <input
          v-if="editingId === category.id"
          :ref="setEditInput"
          v-model="editingValue"
          class="qm-inline-input"
          aria-label="分类名称"
          @click.stop
          @keydown.enter.prevent="commitRename"
          @keydown.esc.prevent="editingId = null"
          @blur="commitRename"
        />
        <span v-else class="label">{{ category.name }}</span>
        <span v-if="editingId !== category.id" class="n">{{ countOf(category.id) }}</span>
        <span v-if="editingId !== category.id" class="tools">
          <button
            v-if="index > 0"
            type="button"
            class="tool"
            aria-label="上移分类"
            @click.stop="emit('move', { id: category.id, direction: 'up' })"
          >↑</button>
          <button
            v-if="index < props.categories.length - 1"
            type="button"
            class="tool"
            aria-label="下移分类"
            @click.stop="emit('move', { id: category.id, direction: 'down' })"
          >↓</button>
          <button
            type="button"
            class="tool"
            aria-label="分类操作"
            aria-haspopup="menu"
            @click.stop="openRowMenu($event, category)"
          >⋯</button>
        </span>
      </div>

      <div v-if="creating" class="qm-cat-row is-editing">
        <span class="dot"></span>
        <input
          ref="createInput"
          v-model="createValue"
          class="qm-inline-input"
          placeholder="分类名称，回车确认"
          aria-label="新分类名称"
          @keydown.enter.prevent="commitCreate"
          @keydown.esc.prevent="creating = false"
          @blur="commitCreate"
        />
      </div>

      <p v-if="!props.categories.length && !creating" class="qm-admin-hint">
        还没有分类。新建一个，文档就能按主题归位。
      </p>
    </div>

    <div class="qm-admin-side-foot">
      <button type="button" class="qm-side-action" @click="startCreate">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14" /><path d="M5 12h14" /></svg>
        新建分类
      </button>
    </div>

    <ActionMenu
      :open="menuOpen"
      :anchor="menuAnchor"
      :items="menuItems"
      @select="onMenuSelect"
      @close="actionMenu.close"
    />
  </aside>
</template>
