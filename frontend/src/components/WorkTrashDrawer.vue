<!-- 作品回收站抽屉：列出已删作品，支持单篇或批量恢复与彻底删除，变更后通知列表与专题刷新。 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { roles as ROLE_LABELS } from '../api/authors'
import { messageOf } from '../api/client'
import { batchWorks, findWorks, type WorkAction, type WorkRow } from '../api/works'
import { requestConfirm } from '../composables/useConfirm'
import { pushToast } from '../composables/useToast'
import QmButton from './QmButton.vue'
import QmPagination from './QmPagination.vue'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: []; changed: [] }>()

const drawerRef = ref<HTMLElement | null>(null)
const closeRef = ref<InstanceType<typeof QmButton> | null>(null)
const items = ref<WorkRow[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const error = ref('')
const busy = ref(false)
const selected = ref<number[]>([])

const pages = computed(() => Math.max(1, Math.ceil(total.value / 30)))
const allChecked = computed(
  () => items.value.length > 0 && items.value.every((w) => selected.value.includes(w.id)),
)

let lastFocused: HTMLElement | null = null
let controller: AbortController | null = null

async function load(targetPage = page.value): Promise<void> {
  controller?.abort()
  const current = new AbortController()
  controller = current
  loading.value = true
  error.value = ''
  try {
    const res = await findWorks(
      { keyword: '', kind: '', tag: '', author_id: null, shelf_id: null, book_id: null, deleted: true },
      targetPage,
      current.signal,
    )
    if (current.signal.aborted) return
    items.value = res.items
    total.value = res.total
    selected.value = []
    if (res.items.length === 0 && targetPage > 1 && res.total > 0) {
      page.value = Math.max(1, Math.ceil(res.total / 30))
    }
  } catch (reason) {
    if (!current.signal.aborted) {
      error.value = messageOf(reason, '加载作品回收站失败')
    }
  } finally {
    if (!current.signal.aborted) {
      loading.value = false
    }
  }
}

function toggleSelect(id: number): void {
  selected.value = selected.value.includes(id)
    ? selected.value.filter((k) => k !== id)
    : [...selected.value, id]
}

function toggleAll(): void {
  if (!items.value.length) return
  selected.value = allChecked.value ? [] : items.value.map((w) => w.id)
}

async function runAction(action: Exclude<WorkAction, 'delete'>, ids: number[], titleHint?: string): Promise<void> {
  if (busy.value || !ids.length) return
  if (action === 'purge') {
    const desc =
      ids.length === 1 && titleHint
        ? `永久删除作品「${titleHint}」及所有文本版本？此操作无法撤销。`
        : `永久删除选中的 ${ids.length} 篇作品及所有文本版本？此操作无法撤销。`
    const ok = await requestConfirm({
      title: '彻底删除作品',
      description: desc,
      confirmLabel: '彻底删除',
      danger: true,
    })
    if (!ok) return
  }
  busy.value = true
  try {
    await batchWorks(ids, action)
    const verb = action === 'restore' ? '恢复' : '彻底删除'
    pushToast({
      message: ids.length === 1 && titleHint ? `已${verb}「${titleHint}」` : `已${verb} ${ids.length} 篇作品`,
      duration: 2200,
    })
    await load(page.value)
    emit('changed')
  } catch (reason) {
    pushToast({ message: messageOf(reason, '作品操作失败') })
  } finally {
    busy.value = false
  }
}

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

watch(page, (next) => {
  if (props.open) void load(next)
})

watch(
  () => props.open,
  async (open) => {
    if (open) {
      lastFocused = document.activeElement as HTMLElement | null
      if (page.value === 1) void load(1)
      else page.value = 1
      await nextTick()
      closeRef.value?.focus()
      window.addEventListener('keydown', onKeydown, true)
    } else {
      controller?.abort()
      window.removeEventListener('keydown', onKeydown, true)
      lastFocused?.focus()
      lastFocused = null
    }
  },
)

onBeforeUnmount(() => {
  controller?.abort()
  window.removeEventListener('keydown', onKeydown, true)
})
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
      aria-label="作品回收站"
    >
      <div class="qm-drawer-head">
        <h2>作品回收站</h2>
        <span v-if="total" class="qm-drawer-count">{{ total }}</span>
        <span class="qm-spacer"></span>
        <QmButton ref="closeRef" icon-only aria-label="关闭作品回收站" @click="emit('close')">
          <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M4 4l8 8M12 4l-8 8" />
          </svg>
        </QmButton>
      </div>

      <div v-if="items.length" class="qm-wtrash-bar">
        <button
          type="button"
          class="qm-wtrash-all"
          :disabled="busy"
          @click="toggleAll"
        >
          <span class="qm-chk" :class="{ checked: allChecked }">{{ allChecked ? '✓' : '' }}</span>
          <span>{{ selected.length ? `已选 ${selected.length} 篇` : '全选本页' }}</span>
        </button>
        <div v-if="selected.length" class="qm-wtrash-batch">
          <QmButton size="sm" :disabled="busy" @click="runAction('restore', selected)">恢复</QmButton>
          <QmButton variant="danger" size="sm" :loading="busy" @click="runAction('purge', selected)">彻底删除</QmButton>
        </div>
      </div>

      <div v-if="error" class="qm-drawer-error">
        <span>{{ error }}</span>
        <QmButton size="sm" @click="load(page)">重试</QmButton>
      </div>
      <div v-else-if="loading && !items.length" class="qm-wtrash-state">正在加载…</div>
      <div v-else-if="!items.length" class="qm-wtrash-state">
        <p>作品回收站为空</p>
      </div>
      <ul v-else class="qm-trash-list">
        <li v-for="w in items" :key="w.id" class="qm-trash-item">
          <button
            type="button"
            class="qm-chk qm-wtrash-chk"
            :class="{ checked: selected.includes(w.id) }"
            :aria-pressed="selected.includes(w.id)"
            :aria-label="`选择 ${w.title}`"
            @click="toggleSelect(w.id)"
          >{{ selected.includes(w.id) ? '✓' : '' }}</button>
          <div class="qm-trash-body">
            <div class="qm-trash-name">{{ w.title }}</div>
            <div class="qm-trash-meta">
              {{ w.authors.map((a) => `${a.name}[${ROLE_LABELS[a.role]}]`).join('、') || '未署作者' }}
              <template v-if="w.kind"> · {{ w.kind }}</template>
            </div>
          </div>
          <div class="qm-trash-acts">
            <button type="button" class="qm-mini" :disabled="busy" @click="runAction('restore', [w.id], w.title)">恢复</button>
            <button type="button" class="qm-mini danger" :disabled="busy" @click="runAction('purge', [w.id], w.title)">彻底删除</button>
          </div>
        </li>
      </ul>

      <footer v-if="pages > 1" class="qm-wtrash-foot">
        <QmPagination v-model:page="page" :total="pages" />
      </footer>
    </aside>
  </Teleport>
</template>

<style scoped>
.qm-wtrash-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 18px;
  border-bottom: 1px solid var(--line);
  background: var(--surface-2);
}
.qm-wtrash-all {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 0;
  background: transparent;
  padding: 2px 0;
  font-size: 12px;
  color: var(--text-2);
  cursor: pointer;
}
.qm-wtrash-all:hover { color: var(--text); }
.qm-wtrash-batch {
  display: flex;
  align-items: center;
  gap: 6px;
}
.qm-chk {
  display: inline-grid;
  place-items: center;
  width: 15px;
  height: 15px;
  flex: none;
  padding: 0;
  border-radius: 4px;
  border: 1.5px solid var(--line-strong);
  background: var(--surface);
  color: var(--on-accent);
  font-size: 10px;
  line-height: 1;
  cursor: pointer;
}
.qm-chk.checked {
  background: var(--accent);
  border-color: var(--accent);
}
.qm-wtrash-chk {
  margin-top: 2px;
}
.qm-wtrash-state {
  flex: 1;
  display: grid;
  place-items: center;
  padding: 24px;
  font-size: 12.5px;
  color: var(--text-3);
}
.qm-wtrash-foot {
  flex: none;
  display: flex;
  justify-content: flex-end;
  padding: 10px 18px;
  border-top: 1px solid var(--line);
}

@media (max-width: 767px) {
  .qm-wtrash-bar { flex-wrap: wrap; padding: 8px 12px; }
  .qm-trash-item { padding: 10px 8px; }
  .qm-trash-acts .qm-mini { min-height: 32px; padding: 0 8px; }
  .qm-wtrash-foot { padding: 10px 12px calc(10px + env(safe-area-inset-bottom)); }
}
</style>
