<!-- 作者列表、精简表格与右侧资料抽屉，详情位置由书库导航持有。 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { getAuthor, type Person } from '../api/authors'
import { useAuthors, useCatalogRequest } from '../composables/useAuthors'
import AuthorDetail from './AuthorDetail.vue'
import AuthorDialog from './AuthorDialog.vue'
import ContextMenu, { type ContextMenuItem } from './ContextMenu.vue'
import QmButton from './QmButton.vue'
import QmPagination from './QmPagination.vue'

const props = defineProps<{ entry: number | null }>()
const emit = defineEmits<{ open: [id: number | null]; book: [id: number]; work: [id: number]; changed: [] }>()

const { keyword, data, error, busy, reload, page, pages } = useAuthors()
const editing = ref(false)
/** 等待详情请求就绪后再打开编辑弹窗，避免 160ms 防抖期间传入空数据。 */
const pendingEditId = ref<number | null>(null)
const authorDialogRef = ref<{ busy: boolean } | null>(null)

const detail = useCatalogRequest(
  (signal) => (props.entry ? getAuthor(props.entry, signal) : Promise.resolve(null)),
  () => props.entry,
)

watch(() => props.entry, (next) => {
  if (pendingEditId.value === null || next === null) {
    editing.value = false
  }
  if (next === null) pendingEditId.value = null
})

watch(() => detail.data.value, (val) => {
  if (val && pendingEditId.value === val.id) {
    pendingEditId.value = null
    editing.value = true
  }
})

const rowMenu = ref<{ open: boolean; x: number; y: number; person: Person | null }>({
  open: false,
  x: 0,
  y: 0,
  person: null,
})

const rowMenuItems = computed<ContextMenuItem[]>(() => [
  { key: 'open', label: '查看资料' },
  { key: 'edit', label: '编辑资料…' },
])

function refresh(id: number | null) {
  editing.value = false
  reload()
  emit('changed')
  if (id === props.entry) detail.reload()
  else emit('open', id)
}

function openCreate() {
  emit('open', null)
  editing.value = true
}

function openRowMenu(event: MouseEvent, person: Person) {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  rowMenu.value = { open: true, x: rect.right, y: rect.bottom + 4, person }
}

function onRowMenuSelect(key: string) {
  const person = rowMenu.value.person
  rowMenu.value.open = false
  if (!person) return
  if (key === 'open') {
    emit('open', person.id)
  } else if (key === 'edit') {
    if (detail.data.value?.id === person.id) {
      editing.value = true
    } else {
      pendingEditId.value = person.id
      emit('open', person.id)
    }
  }
}

/** 保存期间阻止点击遮罩误关弹窗。 */
function closeEditModal() {
  if (authorDialogRef.value?.busy) return
  editing.value = false
}

defineExpose({ openCreate })
</script>

<template>
  <div class="qm-books-filterbar">
    <input
      v-model="keyword"
      type="search"
      class="qm-input qm-books-search"
      aria-label="搜索作者"
      placeholder="搜索姓名或别名…"
    />
    <span class="qm-books-count">{{ data?.total ?? 0 }} 人</span>
  </div>

  <div class="qm-books-scroll">
    <div v-if="busy && !data" class="qm-stage-empty">正在加载作者…</div>
    <div v-else-if="error" class="qm-stage-empty qm-stage-error">
      {{ error }}
      <QmButton size="sm" @click="reload()">重试</QmButton>
    </div>
    <div v-else-if="!data?.total" class="qm-stage-empty qm-empty">
      <p class="qm-empty-title">{{ keyword ? '未找到匹配作者' : '暂无作者记录' }}</p>
      <p class="qm-empty-hint">{{ keyword ? '尝试更换姓名或别名关键词。' : '新建人物后可为书籍与作品分别署名，并按编号区分同名作者。' }}</p>
      <QmButton v-if="keyword" variant="secondary" size="sm" @click="keyword = ''">清空搜索</QmButton>
      <QmButton v-else variant="primary" size="sm" @click="openCreate">＋ 新建作者</QmButton>
    </div>

    <template v-else>
      <div class="qm-table-wrap">
        <table class="qm-books-table qm-authors-table">
          <thead>
            <tr>
              <th>姓名 / 别名</th>
              <th class="qm-col-lifespan">生卒年</th>
              <th class="qm-col-id">编号</th>
              <th class="qm-col-act"></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="person in data.items" :key="person.id">
              <td>
                <button type="button" class="qm-table-title-btn" @click="emit('open', person.id)">
                  {{ person.name }}
                </button>
                <div v-if="person.aliases" class="qm-table-sub">{{ person.aliases }}</div>
              </td>
              <td><span class="qm-muted">{{ person.lifespan || '—' }}</span></td>
              <td><span class="qm-muted-3 qm-num">#{{ person.id }}</span></td>
              <td class="qm-col-act">
                <button
                  type="button"
                  class="qm-row-more"
                  aria-label="更多操作"
                  @click.stop="openRowMenu($event, person)"
                >⋯</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <footer class="qm-list-footer">
        <span class="qm-muted">共 {{ data.total }} 人</span>
        <QmPagination v-if="pages > 1" v-model:page="page" :total="pages" />
      </footer>
    </template>
  </div>

  <ContextMenu
    :open="rowMenu.open"
    :x="rowMenu.x"
    :y="rowMenu.y"
    :items="rowMenuItems"
    @select="onRowMenuSelect"
    @close="rowMenu.open = false"
  />

  <!-- 右侧作者详情抽屉 -->
  <Teleport to="body">
    <div v-if="entry" class="qm-book-drawer-scrim" @mousedown.self="emit('open', null)">
      <aside class="qm-book-drawer" role="dialog" aria-modal="true" aria-label="作者详情">
        <header class="qm-drawer-head">
          <strong class="qm-drawer-head-title">{{ detail.data.value?.name || '作者详情' }}</strong>
          <div class="qm-drawer-head-ops">
            <QmButton v-if="detail.data.value" variant="secondary" size="sm" @click="editing = true">编辑</QmButton>
            <QmButton variant="text" size="sm" @click="emit('open', null)">✕</QmButton>
          </div>
        </header>
        <div class="qm-drawer-body">
          <div v-if="detail.error.value" class="qm-stage-empty qm-stage-error">
            {{ detail.error.value }}
            <QmButton size="sm" @click="detail.reload()">重试</QmButton>
          </div>
          <div v-else-if="!detail.data.value" class="qm-stage-empty">正在加载作者…</div>
          <AuthorDetail
            v-else
            :person="detail.data.value"
            @work="emit('work', $event)"
            @book="emit('book', $event)"
            @deleted="refresh(null)"
          />
        </div>
      </aside>
    </div>
  </Teleport>

  <!-- 新建 / 编辑作者弹窗 -->
  <Teleport to="body">
    <div v-if="editing" class="qm-scrim" @mousedown.self="closeEditModal">
      <div class="qm-dialog qm-author-modal" role="dialog" aria-modal="true">
        <div class="qm-dialog-body qm-author-modal-body">
          <AuthorDialog
            ref="authorDialogRef"
            :person="entry ? detail.data.value ?? undefined : undefined"
            @cancel="editing = false"
            @saved="refresh"
          />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.qm-books-filterbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 36px 14px 24px;
  flex-wrap: wrap;
}
.qm-books-search { width: 240px; }
.qm-books-count {
  margin-left: auto;
  color: var(--text-2);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
}

.qm-books-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 0 24px 40px;
}

.qm-table-wrap {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow-x: auto;
}
.qm-books-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
}
.qm-books-table th,
.qm-books-table td {
  padding: 11px 14px;
  border-bottom: 1px solid var(--line);
  font-size: 13px;
  vertical-align: middle;
}
.qm-books-table th {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.05em;
  color: var(--text-3);
  background: var(--surface-2);
  white-space: nowrap;
}
.qm-books-table tbody tr { transition: background var(--dur) var(--ease); }
.qm-books-table tbody tr:hover td { background: var(--surface-2); }
.qm-books-table tbody tr:last-child td { border-bottom: 0; }

.qm-col-lifespan { width: 150px; }
.qm-col-id { width: 90px; }
.qm-col-act { width: 44px; text-align: right; }

.qm-table-title-btn {
  border: 0;
  background: transparent;
  padding: 0;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text);
  text-align: left;
  cursor: pointer;
}
.qm-table-title-btn:hover { color: var(--accent); text-decoration: underline; text-underline-offset: 2px; }
.qm-table-sub { font-size: 11.5px; color: var(--text-2); margin-top: 2px; }

.qm-row-more {
  width: 26px;
  height: 26px;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  display: inline-grid;
  place-items: center;
  color: var(--text-3);
  cursor: pointer;
  opacity: 0.65;
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease), opacity var(--dur) var(--ease);
}
.qm-books-table tbody tr:hover .qm-row-more { opacity: 1; }
.qm-row-more:hover { background: var(--chip); color: var(--text); }

.qm-muted { color: var(--text-2); font-size: 12.5px; }
.qm-muted-3 { color: var(--text-3); font-size: 11.5px; }
.qm-num { font-variant-numeric: tabular-nums; }

.qm-list-footer {
  margin-top: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.qm-stage-empty {
  padding: 64px 20px;
  text-align: center;
  color: var(--text-3);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.qm-stage-error { color: var(--danger); }
.qm-empty-title { margin: 0; font-size: 14px; font-weight: 600; color: var(--text); }
.qm-empty-hint { margin: 0 0 6px; max-width: 360px; font-size: 12px; line-height: 1.6; color: var(--text-3); }

/* 抽屉样式共用 tokens.css；弹窗外壳如下 */

.qm-author-modal {
  width: min(540px, 100%);
  max-height: 88vh;
}
.qm-author-modal-body {
  padding: 18px 22px 22px;
}
.qm-author-modal-body :deep(.catalog-form) {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
}
.qm-author-modal-body :deep(.catalog-line) {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 4px;
}
.qm-author-modal-body :deep(label) { display: grid; gap: 6px; font-size: 12.5px; color: var(--text-2); }
.qm-author-modal-body :deep(textarea.qm-input) { height: auto; line-height: 1.7; resize: vertical; }
.qm-author-modal-body :deep([role="alert"]) { color: var(--danger); font-size: 12px; margin: 0; }

@media (max-width: 767px) {
  .qm-books-filterbar { padding: 0 14px 10px; gap: 6px; }
  .qm-books-search { width: 100%; }
  .qm-books-count { margin-left: auto; }
  .qm-books-scroll { padding: 0 14px calc(28px + env(safe-area-inset-bottom)); }
  .qm-col-lifespan { display: none; }
  .qm-col-id { width: 60px; }

  /* 窄屏表格与行内操作抬到触控档 */
  .qm-books-table th,
  .qm-books-table td { padding: 10px 8px; }
  .qm-row-more { width: 36px; height: 36px; opacity: 1; }

  /* 新建 / 编辑弹窗：动作行允许换行，外壳贴视口底部安全区 */
  .qm-author-modal { max-height: calc(100dvh - 24px - env(safe-area-inset-bottom)); }
  .qm-author-modal-body { padding: 14px 12px 16px; }
  .qm-author-modal-body :deep(.catalog-line) { flex-wrap: wrap; }
}
</style>
