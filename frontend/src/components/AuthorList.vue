<!-- 作者目录：支持排序、列表/卡片双视图与右侧资料抽屉，详情位置由书库导航持有。 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { getAuthor, type Person, type PersonDetail } from '../api/authors'
import { messageOf } from '../api/client'
import { useAuthors, useCatalogRequest } from '../composables/useAuthors'
import { pushToast } from '../composables/useToast'
import AuthorDetail from './AuthorDetail.vue'
import AuthorDialog from './AuthorDialog.vue'
import ContextMenu, { type ContextMenuItem } from './ContextMenu.vue'
import QmButton from './QmButton.vue'
import QmPagination from './QmPagination.vue'
import QmSegmented from './QmSegmented.vue'

const props = withDefaults(defineProps<{
  entry: number | null
  keyword?: string
}>(), { keyword: '' })
const emit = defineEmits<{
  open: [id: number | null]
  book: [id: number]
  work: [id: number]
  changed: []
  'update:keyword': [val: string]
}>()

const { keyword, data, error, busy, reload, page, pages } = useAuthors()
const editing = ref(false)
/** 编辑表单暂存人物资料：与详情抽屉互斥，避免两层 aria-modal 并存。 */
const editingPerson = ref<PersonDetail | undefined>(undefined)
const reopenDrawerId = ref<number | null>(null)
const authorDialogRef = ref<{ busy: boolean } | null>(null)
const authorDetailRef = ref<{ remove: () => Promise<void>; deleting: boolean } | null>(null)
let editAbort: AbortController | null = null
let editSeq = 0

onBeforeUnmount(() => {
  editAbort?.abort()
})

watch(() => props.keyword, (next) => {
  if (keyword.value !== next) keyword.value = next
}, { immediate: true })
watch(keyword, (next) => {
  if (props.keyword !== next) emit('update:keyword', next)
})

const sortBy = ref<'id' | 'name'>('id')
const viewMode = ref<'list' | 'grid'>('list')
const AUTHOR_VIEW_OPTIONS = [
  { value: 'list' as const, label: '列表' },
  { value: 'grid' as const, label: '卡片' },
]

const sortedItems = computed(() => {
  const list = data.value?.items ?? []
  if (sortBy.value === 'name') {
    return [...list].sort((a, b) => a.name.localeCompare(b.name, 'zh-CN'))
  }
  return list
})

function clearKeyword() {
  keyword.value = ''
  emit('update:keyword', '')
}

const detail = useCatalogRequest(
  (signal) => (props.entry ? getAuthor(props.entry, signal) : Promise.resolve(null)),
  () => props.entry,
)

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
  editingPerson.value = undefined
  reopenDrawerId.value = null
  reload()
  emit('changed')
  if (id === props.entry) detail.reload()
  else emit('open', id)
}

function openCreate() {
  editAbort?.abort()
  reopenDrawerId.value = null
  editingPerson.value = undefined
  emit('open', null)
  editing.value = true
}

function startEditFromDrawer() {
  if (!detail.data.value) return
  reopenDrawerId.value = detail.data.value.id
  editingPerson.value = detail.data.value
  emit('open', null)
  editing.value = true
}

async function startEditFromRow(personId: number) {
  editAbort?.abort()
  const ac = new AbortController()
  editAbort = ac
  const seq = ++editSeq
  try {
    const full = await getAuthor(personId, ac.signal)
    if (ac.signal.aborted || seq !== editSeq) return
    reopenDrawerId.value = null
    editingPerson.value = full
    emit('open', null)
    editing.value = true
  } catch (reason) {
    if (!ac.signal.aborted) {
      pushToast({ message: messageOf(reason, '加载作者资料失败') })
    }
  }
}

function cancelEditModal() {
  editing.value = false
  editingPerson.value = undefined
  const id = reopenDrawerId.value
  reopenDrawerId.value = null
  if (id !== null) emit('open', id)
}

function onCardKey(event: KeyboardEvent, run: () => void) {
  if (event.target !== event.currentTarget) return
  if (event.key !== 'Enter' && event.key !== ' ') return
  event.preventDefault()
  run()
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
      startEditFromDrawer()
    } else {
      void startEditFromRow(person.id)
    }
  }
}

/** 保存期间阻止点击遮罩误关弹窗。 */
function closeEditModal() {
  if (authorDialogRef.value?.busy) return
  cancelEditModal()
}

defineExpose({ openCreate })
</script>

<template>
  <div class="qm-books-scroll">
    <div class="qm-authors-container">
      <div class="qm-control-strip">
        <span class="qm-total-readout">共 {{ data?.total ?? 0 }} 人</span>
        <div class="qm-control-right">
          <button
            type="button"
            class="qm-sort-btn"
            aria-label="切换排序方式"
            @click="sortBy = sortBy === 'id' ? 'name' : 'id'"
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m3 16 4 4 4-4" /><path d="M7 20V4" /><path d="m21 8-4-4-4 4" /><path d="M17 4v16" /></svg>
            <span>{{ sortBy === 'id' ? '按编号' : '按姓名' }}</span>
          </button>
          <QmSegmented
            v-model="viewMode"
            :options="AUTHOR_VIEW_OPTIONS"
            mode="tabs"
            label="视图模式"
            id="qm-authors-view-tabs"
            density="compact"
            fit="content"
          />
        </div>
      </div>

      <div v-if="busy && !data" class="qm-stage-empty">正在加载作者…</div>
      <div v-else-if="error" class="qm-stage-empty qm-stage-error">
        {{ error }}
        <QmButton size="sm" @click="reload()">重试</QmButton>
      </div>
      <div v-else-if="!data?.total" class="qm-stage-empty qm-empty">
        <p class="qm-empty-title">{{ keyword ? '未找到匹配作者' : '暂无作者记录' }}</p>
        <p class="qm-empty-hint">{{ keyword ? '尝试更换姓名或别名关键词。' : '新建人物后可为书籍与作品分别署名，并按编号区分同名作者。' }}</p>
        <QmButton v-if="keyword" variant="secondary" size="sm" @click="clearKeyword">清空搜索</QmButton>
        <QmButton v-else variant="primary" size="sm" @click="openCreate">＋ 新建作者</QmButton>
      </div>

      <template v-else>
        <div v-if="viewMode === 'list'" class="qm-authors-card">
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
              <tr
                v-for="person in sortedItems"
                :key="person.id"
                :class="{ 'is-active': entry === person.id }"
                @click="emit('open', person.id)"
              >
                <td class="qm-col-name">
                  <span class="qm-author-avatar" aria-hidden="true">{{ person.name.slice(0, 1) }}</span>
                  <div class="qm-author-info">
                    <button
                      type="button"
                      class="qm-author-name-btn"
                      @click.stop="emit('open', person.id)"
                    >{{ person.name }}</button>
                    <span v-if="person.aliases" class="qm-author-alias">{{ person.aliases }}</span>
                  </div>
                </td>
                <td class="qm-col-lifespan">
                  <span v-if="person.lifespan" class="qm-lifespan">{{ person.lifespan }}</span>
                  <span v-else class="qm-lifespan is-empty">未录入</span>
                </td>
                <td class="qm-col-id"><span class="qm-id-code">#{{ person.id }}</span></td>
                <td class="qm-col-act">
                  <button
                    type="button"
                    class="qm-row-detail-btn"
                    @click.stop="emit('open', person.id)"
                  >详情</button>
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

        <div v-else class="qm-authors-grid">
          <article
            v-for="person in sortedItems"
            :key="person.id"
            class="qm-author-card"
            role="button"
            tabindex="0"
            :class="{ 'is-active': entry === person.id }"
            @click="emit('open', person.id)"
            @keydown="onCardKey($event, () => emit('open', person.id))"
          >
            <div class="qm-author-card-head">
              <div class="qm-col-name">
                <span class="qm-author-avatar" aria-hidden="true">{{ person.name.slice(0, 1) }}</span>
                <div class="qm-author-info">
                  <span class="qm-author-name">{{ person.name }}</span>
                  <span v-if="person.aliases" class="qm-author-alias">{{ person.aliases }}</span>
                </div>
              </div>
              <span class="qm-id-code">#{{ person.id }}</span>
            </div>
            <div class="qm-author-card-foot">
              <span v-if="person.lifespan" class="qm-lifespan">{{ person.lifespan }}</span>
              <span v-else class="qm-lifespan is-empty">未录入生卒年</span>
              <button
                type="button"
                class="qm-row-more"
                aria-label="更多操作"
                @click.stop="openRowMenu($event, person)"
              >⋯</button>
            </div>
          </article>
        </div>

        <footer v-if="pages > 1" class="qm-list-footer">
          <QmPagination v-model:page="page" :total="pages" />
        </footer>
      </template>
    </div>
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
    <div v-if="entry" class="qm-book-drawer-scrim qm-author-drawer-scrim" @mousedown.self="emit('open', null)">
      <aside class="qm-book-drawer qm-author-drawer" role="dialog" aria-modal="true" aria-label="作者详情">
        <header class="qm-drawer-head qm-author-drawer-head">
          <strong class="qm-drawer-head-title qm-author-drawer-title">作者详情</strong>
          <div class="qm-drawer-head-ops">
            <template v-if="detail.data.value">
              <QmButton variant="secondary" size="sm" @click="startEditFromDrawer">编辑</QmButton>
              <QmButton
                v-if="!detail.data.value.works.length && !detail.data.value.books.length"
                variant="text"
                size="sm"
                class="qm-btn-danger-ghost"
                :loading="authorDetailRef?.deleting"
                @click="authorDetailRef?.remove()"
              >删除</QmButton>
              <span class="qm-head-sep" aria-hidden="true"></span>
            </template>
            <QmButton icon-only variant="text" size="sm" aria-label="关闭" @click="emit('open', null)">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12" /></svg>
            </QmButton>
          </div>
        </header>
        <div class="qm-drawer-body qm-author-drawer-body">
          <div v-if="detail.error.value" class="qm-stage-empty qm-stage-error">
            {{ detail.error.value }}
            <QmButton size="sm" @click="detail.reload()">重试</QmButton>
          </div>
          <div v-else-if="!detail.data.value" class="qm-stage-empty">正在加载作者…</div>
          <AuthorDetail
            v-else
            ref="authorDetailRef"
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
      <div
        class="qm-dialog qm-author-modal"
        role="dialog"
        aria-modal="true"
        :aria-label="editingPerson ? '编辑作者' : '新建作者'"
      >
        <div class="qm-dialog-body qm-author-modal-body">
          <AuthorDialog
            ref="authorDialogRef"
            :person="editingPerson"
            @cancel="cancelEditModal"
            @saved="refresh"
          />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.qm-books-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
}

.qm-authors-container {
  max-width: 1080px;
  width: 100%;
  margin: 0 auto;
  padding: 22px 28px 56px;
}

.qm-control-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 0 14px;
}
.qm-total-readout {
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
}
.qm-control-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
.qm-sort-btn {
  height: 28px;
  padding: 0 10px;
  border-radius: 7px;
  background: var(--surface);
  border: 1px solid var(--line);
  font-size: 12px;
  font-weight: 500;
  color: var(--text-2);
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  transition: color var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
.qm-sort-btn:hover { color: var(--text); border-color: var(--line-strong); }

.qm-authors-card {
  background: var(--surface);
  border-radius: 14px;
  overflow: hidden;
  box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.05), 0 1px 3px rgba(0, 0, 0, 0.025), 0 6px 18px rgba(0, 0, 0, 0.025);
}
:global(html[data-theme="dark"]) .qm-authors-card {
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.07), 0 4px 16px rgba(0, 0, 0, 0.28);
}

.qm-books-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
  display: block;
}
.qm-books-table thead,
.qm-books-table tbody { display: block; }

.qm-books-table thead tr,
.qm-books-table tbody tr {
  display: grid;
  grid-template-columns: minmax(220px, 1.6fr) 160px 84px 96px;
  align-items: center;
  gap: 12px;
  padding: 0 18px;
}
.qm-books-table thead tr {
  height: 38px;
  background: var(--surface-2);
  border-bottom: 1px solid var(--line);
}
.qm-books-table tbody tr {
  min-height: 60px;
  padding-top: 10px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line);
  cursor: pointer;
  transition: background var(--dur) var(--ease);
}
.qm-books-table tbody tr:last-child { border-bottom: 0; }
.qm-books-table tbody tr:hover { background: var(--surface-2); }
.qm-books-table tbody tr.is-active { background: var(--accent-soft); }

.qm-books-table th,
.qm-books-table td {
  padding: 0;
  border-bottom: 0;
  background: transparent;
  min-width: 0;
}
.qm-books-table th {
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--text-3);
  white-space: nowrap;
}
.qm-books-table td { font-size: 13px; }

.qm-col-name {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}
.qm-author-avatar {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  flex: none;
  background: linear-gradient(155deg, #f5f5f8 0%, #e9e9ef 100%);
  border: 1px solid var(--line);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: "Songti SC", "Noto Serif SC", "STSong", Georgia, serif;
  font-size: 16px;
  font-weight: 600;
  color: var(--text);
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
:global(html[data-theme="dark"]) .qm-author-avatar {
  background: linear-gradient(155deg, #2d2d32 0%, #232327 100%);
}
.qm-books-table tbody tr:hover .qm-author-avatar,
.qm-author-card:hover .qm-author-avatar {
  background: var(--accent-soft);
  border-color: transparent;
  color: var(--accent);
}

.qm-author-info {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.qm-author-name-btn {
  border: 0;
  background: transparent;
  padding: 0;
  font-size: 14px;
  font-weight: 650;
  color: var(--text);
  line-height: 1.35;
  text-align: left;
  cursor: pointer;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}
.qm-author-name-btn:hover { color: var(--accent); }
.qm-author-alias {
  font-size: 12px;
  color: var(--text-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-lifespan {
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text-2);
}
.qm-lifespan.is-empty {
  color: var(--text-3);
  opacity: 0.6;
  font-size: 12px;
}
.qm-id-code {
  font-family: var(--mono);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
}

.qm-col-act {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
}
.qm-row-detail-btn {
  height: 25px;
  padding: 0 9px;
  border: 0;
  border-radius: 6px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 11.5px;
  font-weight: 550;
  cursor: pointer;
  opacity: 0;
  pointer-events: none;
  transition: opacity var(--dur) var(--ease), background var(--dur) var(--ease), color var(--dur) var(--ease);
}
.qm-books-table tbody tr:hover .qm-row-detail-btn,
.qm-books-table tbody tr:focus-within .qm-row-detail-btn {
  opacity: 1;
  pointer-events: auto;
}
.qm-row-detail-btn:hover {
  background: var(--accent);
  color: var(--on-accent);
}

.qm-row-more {
  width: 26px;
  height: 26px;
  flex: none;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  display: inline-grid;
  place-items: center;
  color: var(--text-3);
  cursor: pointer;
  opacity: 0.72;
  transition: background var(--dur) var(--ease), color var(--dur) var(--ease), opacity var(--dur) var(--ease);
}
.qm-books-table tbody tr:hover .qm-row-more { opacity: 1; }
.qm-row-more:hover { background: var(--chip); color: var(--text); }

/* 卡片网格视图 */
.qm-authors-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 14px;
}
.qm-author-card {
  background: var(--surface);
  border-radius: 10px;
  box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.05), 0 1px 3px rgba(0, 0, 0, 0.025), 0 6px 18px rgba(0, 0, 0, 0.025);
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  cursor: pointer;
  transition: box-shadow 180ms var(--ease), transform 180ms var(--ease), background var(--dur) var(--ease);
}
.qm-author-card:hover {
  box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.1), 0 4px 12px rgba(0, 0, 0, 0.05), 0 12px 26px rgba(0, 0, 0, 0.04);
  transform: translateY(-1px);
}
.qm-author-card.is-active { background: var(--accent-soft); }
:global(html[data-theme="dark"]) .qm-author-card {
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.07), 0 4px 16px rgba(0, 0, 0, 0.28);
}
:global(html[data-theme="dark"]) .qm-author-card:hover {
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.14), 0 10px 26px rgba(0, 0, 0, 0.42);
}
.qm-author-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.qm-author-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 10px;
  border-top: 1px solid var(--line);
}

.qm-list-footer {
  margin-top: 14px;
  display: flex;
  align-items: center;
  justify-content: flex-end;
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

/* 抽屉容器与吸顶顶栏覆盖 */
.qm-author-drawer-scrim {
  backdrop-filter: blur(2px);
  -webkit-backdrop-filter: blur(2px);
}
@media (prefers-reduced-transparency: reduce) {
  .qm-author-drawer-scrim {
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }
}
.qm-author-drawer {
  width: min(480px, 100vw);
}
.qm-author-drawer-head {
  height: 54px;
  min-height: 54px;
  padding: 0 16px 0 22px;
}
.qm-author-drawer-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--text-2);
}
.qm-author-drawer-body {
  padding: 22px 24px calc(36px + env(safe-area-inset-bottom));
}
.qm-btn-danger-ghost { color: var(--text-2); }
.qm-btn-danger-ghost:hover:not(:disabled) {
  background: var(--danger-soft);
  color: var(--danger);
}
:global(html[data-theme="dark"]) .qm-btn-danger-ghost:hover:not(:disabled) {
  background: rgba(255, 69, 58, 0.16);
}
.qm-head-sep {
  width: 1px;
  height: 16px;
  background: var(--line);
  margin: 0 2px;
}

/* 弹窗外壳 */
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

@media (max-width: 900px) {
  .qm-col-lifespan { display: none; }
  .qm-books-table thead tr,
  .qm-books-table tbody tr {
    grid-template-columns: minmax(160px, 1.5fr) 70px 44px;
    gap: 10px;
    padding: 0 14px;
  }
  .qm-row-detail-btn { display: none; }
}

@media (max-width: 767px) {
  .qm-authors-container { padding: 16px 14px calc(44px + env(safe-area-inset-bottom)); }
  .qm-authors-grid { grid-template-columns: minmax(0, 1fr); }
  .qm-row-more { width: 36px; height: 36px; opacity: 1; }

  /* 新建 / 编辑弹窗：动作行允许换行，外壳贴视口底部安全区 */
  .qm-author-modal { max-height: calc(100dvh - 24px - env(safe-area-inset-bottom)); }
  .qm-author-modal-body { padding: 14px 12px 16px; }
  .qm-author-modal-body :deep(.catalog-line) { flex-wrap: wrap; }
}
</style>
