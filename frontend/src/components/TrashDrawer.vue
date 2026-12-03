<!-- 回收站抽屉：列出已删除文档，支持恢复与彻底删除；彻底删除前二次确认，变更后通知父级刷新知识库计数。 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { requestConfirm } from '../composables/useConfirm'
import { pushToast } from '../composables/useToast'
import { useTrash } from '../composables/useTrash'
import { relativeTime } from '../utils/format'
import type { DocumentSummary } from '../api/types'
import QmButton from './QmButton.vue'

const props = defineProps<{ open: boolean }>()

const emit = defineEmits<{
  close: []
  changed: []
}>()

const { items, loading, error, load, restore, purge } = useTrash()
const drawerRef = ref<HTMLElement | null>(null)
const closeRef = ref<InstanceType<typeof QmButton> | null>(null)
/** 单条操作进行中的标识：同一时刻只允许一个请求，避免按钮被连点。 */
const busyId = ref<number | null>(null)
/** 关闭后把焦点还给打开抽屉前的元素，键盘用户不丢失位置。 */
let lastFocused: HTMLElement | null = null

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    event.stopPropagation()
    emit('close')
    return
  }
  if (event.key !== 'Tab') return
  const root = drawerRef.value
  if (!root) return
  const focusables = [...root.querySelectorAll<HTMLElement>('button:not(:disabled)')]
  if (!focusables.length) return
  const first = focusables[0]
  const last = focusables[focusables.length - 1]
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first.focus()
  }
}

watch(
  () => props.open,
  async (open) => {
    if (open) {
      lastFocused = document.activeElement as HTMLElement | null
      void load(true)
      await nextTick()
      closeRef.value?.focus()
      window.addEventListener('keydown', onKeydown, true)
    } else {
      window.removeEventListener('keydown', onKeydown, true)
      lastFocused?.focus()
      lastFocused = null
    }
  },
)

async function onRestore(doc: DocumentSummary): Promise<void> {
  if (busyId.value !== null) return
  busyId.value = doc.id
  const ok = await restore(doc.id)
  busyId.value = null
  if (!ok) return
  pushToast({ message: `已恢复「${doc.title}」`, duration: 2200 })
  emit('changed')
}

/** 彻底删除属不可逆操作，先经确认框；确认后才发请求并刷新知识库。 */
async function onPurge(doc: DocumentSummary): Promise<void> {
  if (busyId.value !== null) return
  const confirmed = await requestConfirm({
    title: `彻底删除「${doc.title}」？`,
    description: '正文会被永久移除，无法恢复。若只想让它回到原知识库，请选择「恢复」。',
    confirmLabel: '彻底删除',
    danger: true,
  })
  if (!confirmed) return
  busyId.value = doc.id
  const ok = await purge(doc.id)
  busyId.value = null
  if (!ok) return
  pushToast({ message: `已彻底删除「${doc.title}」`, duration: 2200 })
  emit('changed')
}

function metaOf(doc: DocumentSummary): string {
  const parts = [doc.is_group ? '分组' : doc.category_name || '暂存箱']
  if (doc.deleted_at) parts.push(`${relativeTime(doc.deleted_at)}删除`)
  return parts.join(' · ')
}

onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown, true))
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim qm-drawer-scrim" @click.self="emit('close')"></div>
    <aside
      v-if="props.open"
      ref="drawerRef"
      class="qm-drawer"
      role="dialog"
      aria-modal="true"
      aria-label="回收站"
    >
      <div class="qm-drawer-head">
        <h2>回收站</h2>
        <span v-if="items.length" class="qm-drawer-count">{{ items.length }}</span>
        <span class="qm-spacer"></span>
        <QmButton ref="closeRef" icon-only aria-label="关闭回收站" @click="emit('close')">
          <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M4 4l8 8M12 4l-8 8" />
          </svg>
        </QmButton>
      </div>
      <p class="qm-drawer-sub">删除的文档保留原文，恢复后回到原知识库；彻底删除不可撤销。</p>

      <p v-if="error" class="qm-drawer-error" role="alert">{{ error }}</p>

      <div class="qm-trash-list">
        <p v-if="loading && !items.length" class="qm-empty">加载中…</p>
        <p v-else-if="!items.length" class="qm-empty">回收站为空</p>
        <template v-else>
          <div v-for="doc in items" :key="doc.id" class="qm-trash-item">
            <span class="qm-trash-body">
              <span class="qm-trash-name">{{ doc.title }}</span>
              <span class="qm-trash-meta">{{ metaOf(doc) }}</span>
            </span>
            <span class="qm-trash-acts">
              <button type="button" class="qm-mini" :disabled="busyId !== null" @click="onRestore(doc)">恢复</button>
              <button type="button" class="qm-mini danger" :disabled="busyId !== null" @click="onPurge(doc)">彻底删除</button>
            </span>
          </div>
        </template>
      </div>
    </aside>
  </Teleport>
</template>
