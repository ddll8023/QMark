<!-- 共享阅读器：独立作品只读展示；书内普通章可编辑，收录项按版本读取，仅允许解除引用；章节与小节可单向软链接作品。 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import BookChapterImportDialog from './BookChapterImportDialog.vue'
import WorkLinkPicker from './WorkLinkPicker.vue'
import WorkPicker from './WorkPicker.vue'
import QmButton from './QmButton.vue'
import {
  createBookChapter,
  deleteBookChapter,
  deleteChapterLink,
  fetchBookChapterDetail,
  fetchBookDetail,
  fetchChapterLinks,
  importBookChapters,
  updateBookChapter,
  type BookChapterDetail,
  type BookChapterLink,
  type BookChapterSummary,
  type BookDetail,
} from '../api/books'
import { isAppError, messageOf } from '../api/client'
import { requestConfirm } from '../composables/useConfirm'
import { useMediaQuery } from '../composables/useMediaQuery'
import { pushToast } from '../composables/useToast'
import { createMarkdown } from '../utils/markdown'

/** 与文档预览一致：渲染前剥离小节锚点标记行，锚点只用于标题定位。 */
const ANCHOR_LINE_RE = /^[ \t]*<!--\s*qmark-anchor:[^>]*-->[ \t]*$/gm

interface PageHeading {
  id: string
  level: number
  text: string
  /** 小节锚点；独立作品正文没有锚点。 */
  anchor?: string
}

const props = withDefaults(defineProps<{ bookId?: number; standalone?: string }>(), { bookId: 0 })
const picking = ref(false)
/** 收录成功后刷新目录，按新目录项编号定位，不以文本编号代替章节编号。 */
function included(id: number) {
  picking.value = false
  void loadBookAndSelect(id)
}
const emit = defineEmits<{ back: []; work: [id: number] }>()

const book = ref<BookDetail | null>(null)
const chapters = ref<BookChapterSummary[]>([])
const activeChapterId = ref<number | null>(null)
const chapterDetail = ref<BookChapterDetail | null>(null)

const loadingBook = ref(false)
const loadingChapter = ref(false)
const saving = ref(false)
const mode = ref<'read' | 'edit'>('read')
/** 窄屏（< 768px）目录默认收起并改为抽屉，大纲只在宽于 960px 时可用。 */
const isNarrow = useMediaQuery('(max-width: 767px)')
const outlineAvailable = useMediaQuery('(min-width: 961px)')
const tocOpen = ref(!isNarrow.value)
const outlineOpen = ref(true)
watch(isNarrow, (narrow) => {
  tocOpen.value = !narrow
})

const editTitle = ref('')
const editContent = ref('')
/** 章节作品软链接（只作单向跳转）：章级链接显示在章头，小节链接附着在正文标题旁。 */
const linking = ref(false)
const chapterLinks = ref<BookChapterLink[]>([])
const importOpen = ref(false)
const importSaving = ref(false)
const importError = ref<string | null>(null)

const stageRef = ref<HTMLElement | null>(null)
let chapterController: AbortController | null = null
let chapterSeq = 0

const md = createMarkdown()

const activeIndex = computed(() => chapters.value.findIndex((c) => c.id === activeChapterId.value))
const prevChapter = computed(() => (activeIndex.value > 0 ? chapters.value[activeIndex.value - 1] : null))
const nextChapter = computed(() =>
  activeIndex.value >= 0 && activeIndex.value < chapters.value.length - 1
    ? chapters.value[activeIndex.value + 1]
    : null,
)
const dirty = computed(
  () =>
    mode.value === 'edit' &&
    chapterDetail.value !== null &&
    (editTitle.value !== chapterDetail.value.title || editContent.value !== chapterDetail.value.content),
)

/** 章头展示章级链接，以及小节锚点已找不到的失效链接；正常小节链接附着在正文标题旁。 */
const headLinks = computed(() => chapterLinks.value.filter((link) => !link.anchor || link.section_missing))

/** 复用 Markdown 渲染独立文本或章节；作品保留诗行，小节标题以稳定锚点为 id 并附着链接标记。 */
const renderedChapter = computed<{ html: string; headings: PageHeading[] }>(() => {
  const source = props.standalone ?? chapterDetail.value?.content ?? ''
  if (!source.trim()) return { html: '', headings: [] }

  const headings: PageHeading[] = []
  const anchors = chapterDetail.value?.headings ?? []
  const byAnchor = new Map<string, BookChapterLink[]>()
  for (const link of chapterLinks.value) {
    if (!link.anchor || link.section_missing) continue
    const list = byAnchor.get(link.anchor) ?? []
    list.push(link)
    byAnchor.set(link.anchor, list)
  }
  // 诗行不按普通 Markdown 软换行合并。
  md.set({ breaks: props.standalone !== undefined || Boolean(chapterDetail.value?.text_id) })
  const rawHtml = md.render(source.replace(ANCHOR_LINE_RE, ''))
  const doc = new DOMParser().parseFromString(rawHtml, 'text/html')
  const nodes = doc.body.querySelectorAll('h1, h2, h3, h4, h5, h6')
  nodes.forEach((node, idx) => {
    const anchor = anchors[idx]?.anchor
    const id = anchor ? `h-${anchor}` : `ch-h-${idx + 1}`
    node.id = id
    const level = Number(node.tagName.slice(1)) || 2
    const text = (node.textContent || '').trim() || `小节 ${idx + 1}`
    if (level <= 4) headings.push({ id, level, text, anchor })
    const attached = anchor ? byAnchor.get(anchor) : undefined
    if (!attached?.length) return
    const wrap = doc.createElement('span')
    wrap.className = 'qm-reader-hlinks'
    for (const link of attached) {
      const main = doc.createElement('button')
      main.type = 'button'
      main.className = `qm-reader-wlink-main${link.valid ? '' : ' is-invalid'}`
      main.dataset.linkWork = String(link.work_id)
      main.dataset.valid = link.valid ? '1' : '0'
      main.textContent = link.work_title || '作品已失效'
      main.title = link.valid ? `打开作品：${link.work_title}` : '作品或原小节已不存在'
      wrap.appendChild(main)
      const remove = doc.createElement('button')
      remove.type = 'button'
      remove.className = 'qm-reader-wlink-x'
      remove.dataset.unlink = String(link.id)
      remove.setAttribute('aria-label', `移除链接 ${link.title}`)
      remove.textContent = '×'
      wrap.appendChild(remove)
    }
    node.appendChild(wrap)
  })
  return { html: doc.body.innerHTML, headings }
})

async function loadBookAndSelect(preferChapterId?: number | null): Promise<void> {
  loadingBook.value = true
  try {
    const detail = await fetchBookDetail(props.bookId)
    book.value = detail
    chapters.value = detail.chapters
    if (!detail.chapters.length) {
      activeChapterId.value = null
      chapterDetail.value = null
      return
    }
    const targetId =
      preferChapterId && detail.chapters.some((c) => c.id === preferChapterId)
        ? preferChapterId
        : detail.chapters[0].id
    await selectChapter(targetId)
  } catch (error) {
    pushToast({ message: messageOf(error, '加载书籍目录失败') })
  } finally {
    loadingBook.value = false
  }
}

async function selectChapter(id: number): Promise<void> {
  if (dirty.value) {
    const ok = await requestConfirm({
      title: '放弃未保存改动',
      description: '当前章节存在未保存的编辑内容，切换章节将丢失改动。',
      confirmLabel: '放弃并切换',
      danger: true,
    })
    if (!ok) return
  }

  activeChapterId.value = id
  if (isNarrow.value) tocOpen.value = false
  chapterDetail.value = null
  chapterLinks.value = []
  mode.value = 'read'
  chapterController?.abort()
  const seq = ++chapterSeq
  chapterController = new AbortController()
  loadingChapter.value = true
  try {
    const [detail, links] = await Promise.all([
      fetchBookChapterDetail(id, chapterController.signal),
      fetchChapterLinks(id, chapterController.signal).catch(() => [] as BookChapterLink[]),
    ])
    if (seq !== chapterSeq) return
    chapterDetail.value = detail
    chapterLinks.value = links
    editTitle.value = detail.title
    editContent.value = detail.content
    stageRef.value?.scrollTo({ top: 0 })
  } catch (error) {
    if (seq !== chapterSeq) return
    if (isAppError(error) && error.kind === 'cancelled') return
    pushToast({ message: messageOf(error, '加载章节正文失败') })
  } finally {
    if (seq === chapterSeq) loadingChapter.value = false
  }
}

function enterEdit(): void {
  if (!chapterDetail.value) return
  editTitle.value = chapterDetail.value.title
  editContent.value = chapterDetail.value.content
  mode.value = 'edit'
}

async function saveChapter(): Promise<void> {
  if (!chapterDetail.value || saving.value) return
  const title = editTitle.value.trim()
  if (!title) {
    pushToast({ message: '章节标题不能为空' })
    return
  }
  saving.value = true
  try {
    const updated = await updateBookChapter({
      id: chapterDetail.value.id,
      title,
      content: editContent.value,
    })
    chapterDetail.value = updated
    const item = chapters.value.find((c) => c.id === updated.id)
    if (item) {
      item.title = updated.title
      item.word_count = updated.word_count
    }
    // 正文保存后后端已按锚点刷新标题快照，这里取回最新链接状态。
    chapterLinks.value = await fetchChapterLinks(updated.id).catch(() => chapterLinks.value)
    mode.value = 'read'
    pushToast({ message: '章节已保存' })
  } catch (error) {
    pushToast({ message: messageOf(error, '保存章节失败') })
  } finally {
    saving.value = false
  }
}

async function addNewChapter(): Promise<void> {
  if (dirty.value) {
    const ok = await requestConfirm({
      title: '放弃未保存改动',
      description: '当前章节存在未保存的编辑内容，新建章节将放弃改动。',
      confirmLabel: '放弃并新建',
      danger: true,
    })
    if (!ok) return
  }
  try {
    const created = await createBookChapter({
      book_id: props.bookId,
      title: `第 ${chapters.value.length + 1} 章`,
      content: '',
    })
    chapters.value.push({
      id: created.id,
      book_id: created.book_id,
      title: created.title,
      word_count: created.word_count,
      sort_order: created.sort_order,
      updated_at: created.updated_at,
    })
    activeChapterId.value = created.id
    chapterDetail.value = created
    chapterLinks.value = []
    editTitle.value = created.title
    editContent.value = created.content
    mode.value = 'edit'
    if (isNarrow.value) tocOpen.value = false
  } catch (error) {
    pushToast({ message: messageOf(error, '新建章节失败') })
  }
}

/** 普通章删除自身正文；收录项只解除目录引用，原作品不变。 */
async function removeCurrentChapter(): Promise<void> {
  if (!chapterDetail.value) return
  const target = chapterDetail.value
  const ok = await requestConfirm({
    title: target.text_id ? '解除收录' : '删除章节',
    description: target.text_id ? '从目录移除该引用，原作品和文本不变。' : `确认永久删除章节「${target.title}」？`,
    confirmLabel: target.text_id ? '解除收录' : '删除',
    danger: true,
  })
  if (!ok) return
  try {
    await deleteBookChapter(target.id)
    const idx = chapters.value.findIndex((c) => c.id === target.id)
    chapters.value = chapters.value.filter((c) => c.id !== target.id)
    pushToast({ message: target.text_id ? '已解除收录' : '已删除章节' })
    if (chapters.value.length) {
      const next = chapters.value[Math.min(idx, chapters.value.length - 1)]
      await selectChapter(next.id)
    } else {
      activeChapterId.value = null
      chapterDetail.value = null
      chapterLinks.value = []
      mode.value = 'read'
    }
  } catch (error) {
    pushToast({ message: messageOf(error, '删除章节失败') })
  }
}

async function handleImportChapters(
  importedList: { title: string; content: string }[],
  replaceExisting: boolean,
): Promise<void> {
  importSaving.value = true
  importError.value = null
  try {
    const res = await importBookChapters({
      book_id: props.bookId,
      chapters: importedList,
      replace_existing: replaceExisting,
    })
    importOpen.value = false
    pushToast({ message: `已成功导入 ${res.length} 章` })
    await loadBookAndSelect(res[0]?.id ?? null)
  } catch (error) {
    importError.value = messageOf(error, '导入章节失败')
  } finally {
    importSaving.value = false
  }
}

function scrollToHeading(id: string): void {
  const el = stageRef.value?.querySelector<HTMLElement>(`#${CSS.escape(id)}`)
  el?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

/** 软链接创建成功后只刷新链接，不重载章节正文。 */
async function linkAdded(): Promise<void> {
  linking.value = false
  if (!chapterDetail.value) return
  try {
    chapterLinks.value = await fetchChapterLinks(chapterDetail.value.id)
    pushToast({ message: '已链接作品' })
  } catch (error) {
    pushToast({ message: messageOf(error, '刷新链接失败') })
  }
}

function openLink(link: BookChapterLink): void {
  if (!link.valid || link.work_deleted) return
  emit('work', link.work_id)
}

async function removeLink(linkId: number): Promise<void> {
  try {
    await deleteChapterLink(linkId)
    chapterLinks.value = chapterLinks.value.filter((link) => link.id !== linkId)
    pushToast({ message: '已移除链接' })
  } catch (error) {
    pushToast({ message: messageOf(error, '移除链接失败') })
  }
}

/** 正文内的小节链接标记由渲染 DOM 生成，点击走事件委托区分跳转与移除。 */
function handlePreviewClick(event: MouseEvent): void {
  const target = event.target as HTMLElement | null
  if (!target) return
  const remove = target.closest<HTMLElement>('[data-unlink]')
  if (remove) {
    event.preventDefault()
    void removeLink(Number(remove.dataset.unlink))
    return
  }
  const main = target.closest<HTMLElement>('[data-link-work]')
  if (!main) return
  event.preventDefault()
  if (main.dataset.valid === '1') emit('work', Number(main.dataset.linkWork))
}

async function handleBack(): Promise<void> {
  if (dirty.value) {
    const ok = await requestConfirm({
      title: '放弃未保存改动',
      description: '当前章节存在未保存的编辑内容，返回书库将丢失改动。',
      confirmLabel: '放弃并返回',
      danger: true,
    })
    if (!ok) return
  }
  emit('back')
}

onMounted(() => {
  if (props.bookId) void loadBookAndSelect()
})

onBeforeUnmount(() => {
  chapterController?.abort()
})

watch(
  () => props.bookId,
  () => {
    void loadBookAndSelect()
  },
)
</script>

<template>
  <div v-if="standalone !== undefined" class="qm-sheet qm-reader-sheet">
    <div v-if="renderedChapter.html" class="qm-preview" v-html="renderedChapter.html"></div>
    <p v-else>暂无正文</p>
  </div>
  <WorkPicker v-else-if="picking" :book-id="bookId" @added="included" @close="picking = false" />
  <WorkLinkPicker
    v-else-if="linking && chapterDetail"
    :chapter-id="chapterDetail.id"
    :chapter-title="chapterDetail.title"
    :headings="chapterDetail.headings"
    @added="linkAdded"
    @close="linking = false"
  />
  <div v-else class="qm-reader-shell">
    <div
      v-if="isNarrow && tocOpen"
      class="qm-reader-toc-scrim"
      aria-hidden="true"
      @click="tocOpen = false"
    ></div>
    <!-- 左栏：全书章节目录 -->
    <aside v-show="tocOpen" class="qm-reader-toc" aria-label="书籍章节目录">
      <div class="qm-reader-toc-head">
        <strong class="qm-reader-book-name">{{ book?.title || '加载中…' }}</strong>
        <div class="qm-reader-toc-ops">
          <QmButton variant="text" size="sm" :disabled="dirty || saving || loadingBook" @click="picking = true">收录</QmButton>
          <QmButton variant="text" size="sm" @click="importOpen = true">导入</QmButton>
          <QmButton variant="text" size="sm" @click="addNewChapter">＋ 章</QmButton>
        </div>
      </div>

      <div v-if="loadingBook" class="qm-reader-toc-empty">加载目录…</div>
      <div v-else-if="!chapters.length" class="qm-reader-toc-empty">
        <p>暂无章节正文</p>
        <QmButton variant="primary" size="sm" @click="importOpen = true">导入文本拆章</QmButton>
        <QmButton variant="secondary" size="sm" @click="addNewChapter">手动新建章节</QmButton>
      </div>
      <ul v-else class="qm-reader-toc-list">
        <li
          v-for="(ch, idx) in chapters"
          :key="ch.id"
          class="qm-reader-toc-item"
          :class="{ active: ch.id === activeChapterId }"
          @click="selectChapter(ch.id)"
        >
          <span class="qm-reader-toc-title">{{ idx + 1 }}. {{ ch.text_id ? '↗ ' : '' }}{{ ch.title }}</span>
          <span class="qm-reader-toc-wc">{{ ch.word_count }}</span>
        </li>
      </ul>
    </aside>

    <!-- 中间：工具条 + 纸面阅读/编辑区 -->
    <section class="qm-reader-center">
      <header class="qm-toolbar qm-reader-toolbar">
        <QmButton variant="secondary" size="sm" class="qm-reader-back" @click="handleBack">
          <span class="qm-back-wide">← 返回书库</span><span class="qm-back-narrow">← 返回</span>
        </QmButton>
        <QmButton
          icon-only
          size="sm"
          aria-label="切换章节目录"
          title="切换章节目录"
          @click="tocOpen = !tocOpen"
        >
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect x="2.2" y="2.8" width="11.6" height="10.4" rx="1.8" />
            <path d="M6 2.8v10.4" />
          </svg>
        </QmButton>

        <QmButton v-if="chapterDetail?.text_id" variant="text" @click="removeCurrentChapter">解除收录</QmButton>
        <div v-else-if="chapterDetail" class="qm-seg" role="tablist" aria-label="阅读或编辑">
          <button
            type="button"
            class="qm-seg-item"
            :class="{ active: mode === 'read' }"
            @click="mode = 'read'"
          >阅读</button>
          <button
            type="button"
            class="qm-seg-item"
            :class="{ active: mode === 'edit' }"
            @click="enterEdit"
          >编辑</button>
        </div>

        <span class="qm-spacer"></span>

        <template v-if="chapterDetail && mode === 'edit'">
          <QmButton variant="danger" size="sm" @click="removeCurrentChapter">删除本章</QmButton>
          <QmButton variant="primary" size="sm" :loading="saving" @click="saveChapter">保存章节</QmButton>
        </template>
        <QmButton
          v-if="chapterDetail && mode === 'read'"
          variant="text"
          size="sm"
          @click="linking = true"
        >链接作品</QmButton>
        <QmButton
          v-if="chapterDetail && mode === 'read' && outlineAvailable"
          variant="secondary"
          size="sm"
          class="qm-reader-outline-toggle"
          @click="outlineOpen = !outlineOpen"
        >
          {{ outlineOpen ? '收起大纲' : '页内大纲' }}
        </QmButton>
      </header>

      <div ref="stageRef" class="qm-stage">
        <div v-if="loadingChapter" class="qm-reader-empty">正在加载章节正文…</div>
        <div v-else-if="!chapterDetail" class="qm-reader-empty">
          <p>请从左侧选择章节，或导入整本 `.txt` / `.md` 文本。</p>
        </div>

        <!-- 阅读态：复用 QMark 760px 纸面排版与共享 Markdown 渲染 -->
        <article v-else-if="mode === 'read'" class="qm-sheet qm-reader-sheet">
          <header class="qm-doc-head">
            <div class="qm-doc-kicker">
              <span class="qm-doc-kicker-tag">第 {{ activeIndex + 1 }} / {{ chapters.length }} 章</span>
              <span>{{ chapterDetail.word_count }} 字</span>
            </div>
            <h1 class="qm-reader-ch-title">{{ chapterDetail.title }}</h1>
            <div v-if="headLinks.length" class="qm-reader-wlinks" aria-label="本章链接的作品">
              <span
                v-for="link in headLinks"
                :key="link.id"
                class="qm-reader-wlink"
                :class="{ 'is-invalid': !link.valid }"
              >
                <button
                  type="button"
                  class="qm-reader-wlink-main"
                  :disabled="!link.valid"
                  :title="link.valid ? `打开作品：${link.work_title}` : '作品或原小节已不存在'"
                  @click="openLink(link)"
                >{{ link.section_missing ? `${link.title}（小节已不存在）` : link.title }} → {{ link.work_title || '作品已失效' }}</button>
                <button
                  type="button"
                  class="qm-reader-wlink-x"
                  :aria-label="`移除链接 ${link.title}`"
                  @click="removeLink(link.id)"
                >×</button>
              </span>
            </div>
          </header>

          <div
            v-if="renderedChapter.html"
            class="qm-preview"
            v-html="renderedChapter.html"
            @click="handlePreviewClick"
          ></div>
          <p v-else class="qm-reader-empty-inline">{{ chapterDetail.text_id ? '此版本暂无正文，请在作品中编辑。' : '本章暂无正文，点击上方「编辑」开始录入。' }}</p>

          <footer class="qm-reader-pager">
            <QmButton
              variant="secondary"
              size="md"
              :disabled="!prevChapter"
              @click="prevChapter && selectChapter(prevChapter.id)"
            >
              <span>← 上一章</span><span v-if="prevChapter" class="qm-pager-wide">：{{ prevChapter.title }}</span>
            </QmButton>
            <QmButton
              variant="secondary"
              size="md"
              :disabled="!nextChapter"
              @click="nextChapter && selectChapter(nextChapter.id)"
            >
              <span>下一章 →</span><span v-if="nextChapter" class="qm-pager-wide">：{{ nextChapter.title }}</span>
            </QmButton>
          </footer>
        </article>

        <!-- 编辑态 -->
        <div v-else class="qm-sheet qm-reader-sheet qm-reader-editor">
          <input
            v-model="editTitle"
            class="qm-doc-title-input"
            maxlength="255"
            placeholder="章节标题"
            aria-label="章节标题"
          />
          <textarea
            v-model="editContent"
            class="qm-input qm-reader-textarea"
            placeholder="在此输入或粘贴本章 Markdown / 纯文本正文…"
            aria-label="章节正文"
          />
        </div>
      </div>
    </section>

    <!-- 右栏：当前章页内分标题大纲 -->
    <aside
      v-if="chapterDetail && mode === 'read' && outlineOpen && renderedChapter.headings.length"
      class="qm-reader-outline"
      aria-label="页内分标题"
    >
      <div class="qm-reader-outline-head">本章标题</div>
      <ul class="qm-reader-outline-list">
        <li
          v-for="h in renderedChapter.headings"
          :key="h.id"
          class="qm-reader-outline-item"
          :style="{ paddingLeft: `${8 + (h.level - 1) * 12}px` }"
          @click="scrollToHeading(h.id)"
        >
          {{ h.text }}
        </li>
      </ul>
    </aside>

    <BookChapterImportDialog
      :open="importOpen"
      :book-title="book?.title || ''"
      :has-existing-chapters="chapters.length > 0"
      :saving="importSaving"
      :error="importError"
      @submit="handleImportChapters"
      @close="importOpen = false"
    />
  </div>
</template>

<style scoped>
.qm-reader-shell {
  flex: 1;
  min-width: 0;
  width: 100%;
  height: 100%;
  min-height: 0;
  display: flex;
  background: var(--canvas-bg, var(--bg));
}

.qm-reader-toc {
  width: 260px;
  flex-shrink: 0;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.qm-reader-toc-head {
  padding: 12px 10px 8px;
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.qm-reader-book-name {
  font-size: 13px;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reader-toc-ops {
  display: flex;
  gap: 2px;
  flex-shrink: 0;
}

.qm-reader-toc-list {
  flex: 1;
  overflow-y: auto;
  scrollbar-gutter: stable;
  list-style: none;
  margin: 0;
  padding: 6px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.qm-reader-toc-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 8px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 13px;
}

.qm-reader-toc-item:hover {
  background: var(--line);
}

.qm-reader-toc-item.active {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 600;
}

.qm-reader-toc-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reader-toc-wc {
  font-size: 11px;
  color: var(--text-3);
  flex-shrink: 0;
}

.qm-reader-toc-empty {
  padding: 24px 12px;
  text-align: center;
  color: var(--text-3);
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: center;
}

.qm-reader-center {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.qm-reader-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  background: var(--surface);
  border-bottom: 1px solid var(--line);
}

.qm-reader-sheet {
  width: 100%;
  max-width: 760px;
}

.qm-reader-ch-title {
  margin: 0;
  font-size: clamp(20px, 2vw, 26px);
  line-height: 1.35;
}

.qm-reader-pager {
  margin-top: 36px;
  padding-top: 18px;
  border-top: 1px solid var(--line);
  display: flex;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.qm-reader-editor {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-height: 72vh;
}

.qm-reader-textarea {
  flex: 1;
  min-height: 55vh;
  resize: vertical;
  font-family: var(--mono);
  font-size: var(--reading-size);
  line-height: 1.7;
}

.qm-reader-outline {
  width: 220px;
  flex-shrink: 0;
  background: var(--surface);
  border-left: 1px solid var(--line);
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 12px 8px;
}

.qm-reader-outline-head {
  padding: 0 8px 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-3);
}

.qm-reader-outline-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.qm-reader-outline-item {
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12.5px;
  color: var(--text-2);
  cursor: pointer;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reader-outline-item:hover {
  background: var(--line);
  color: var(--text);
}

/* 章节作品软链接：章头 chip 与正文小节标题旁的跳转标记 */
.qm-reader-wlinks {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.qm-reader-wlink,
.qm-reader-hlinks {
  display: inline-flex;
  align-items: center;
  gap: 0;
  vertical-align: middle;
}

.qm-reader-hlinks {
  margin-left: 8px;
  font-size: 11.5px;
  font-weight: 400;
  line-height: 1.4;
}

.qm-reader-wlink-main {
  border: 1px solid var(--line);
  background: var(--accent-soft);
  color: var(--accent);
  border-radius: var(--radius-sm) 0 0 var(--radius-sm);
  padding: 2px 8px;
  font-size: 11.5px;
  line-height: 1.5;
  cursor: pointer;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-reader-wlink-main:hover {
  border-color: var(--accent);
}

.qm-reader-wlink-main:disabled,
.qm-reader-wlink-main.is-invalid {
  background: transparent;
  color: var(--text-3);
  cursor: not-allowed;
}

.qm-reader-hlinks .qm-reader-wlink-main {
  border-radius: var(--radius-sm) 0 0 var(--radius-sm);
}

.qm-reader-wlink-x {
  border: 1px solid var(--line);
  border-left: 0;
  background: var(--surface);
  color: var(--text-3);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  padding: 2px 6px;
  font-size: 11.5px;
  line-height: 1.5;
  cursor: pointer;
}

.qm-reader-wlink-x:hover {
  color: var(--text);
  background: var(--line);
}

.qm-reader-empty,
.qm-reader-empty-inline {
  padding: 40px 16px;
  text-align: center;
  color: var(--text-3);
}

/* 窄屏文案切换：桌面保留完整文案，窄屏压缩为短文案 */
.qm-back-narrow { display: none; }

@media (max-width: 960px) {
  .qm-reader-outline {
    display: none;
  }
}

@media (max-width: 767px) {
  /* 工具栏单行：去胶囊外壳、压紧按钮，返回文案收短，极窄屏允许内部横滚 */
  .qm-reader-toolbar {
    flex: none;
    flex-wrap: nowrap;
    gap: 6px;
    padding: 6px 10px;
    border: 0;
    border-bottom: 1px solid var(--line);
    border-radius: 0;
    background: var(--surface);
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
    box-shadow: none;
    overflow-x: auto;
    scrollbar-width: none;
  }
  .qm-reader-toolbar::-webkit-scrollbar { display: none; }
  .qm-reader-toolbar .qm-btn { flex: none; min-height: 32px; padding: 0 8px; font-size: 11.5px; }
  .qm-reader-toolbar .qm-btn.is-icon { width: 32px; min-width: 32px; padding: 0; }
  .qm-reader-toolbar .qm-seg { flex: none; }
  .qm-reader-toolbar .qm-seg-item { flex: none; min-height: 28px; padding: 0 8px; font-size: 11.5px; }
  .qm-back-wide { display: none; }
  .qm-back-narrow { display: inline; }

  /* 目录改为左侧抽屉：贴顶栏下缘，选中章节或点遮罩即收起 */
  .qm-reader-toc {
    position: fixed;
    top: 56px;
    bottom: 0;
    left: 0;
    z-index: 60;
    width: min(300px, 84vw);
    padding-bottom: env(safe-area-inset-bottom);
    box-shadow: var(--float-shadow);
  }
  .qm-reader-toc-scrim {
    position: fixed;
    inset: 56px 0 0 0;
    z-index: 55;
    background: rgba(0, 0, 0, 0.28);
  }
  .qm-reader-toc-head { padding: 10px 8px; }
  .qm-reader-toc-head .qm-btn { min-height: 32px; }
  .qm-reader-toc-item { min-height: 40px; font-size: 13.5px; }

  /* 章节翻页：窄屏隐去长章节名，只保留方向 */
  .qm-pager-wide { display: none; }
  .qm-reader-pager { margin-top: 24px; }
  .qm-reader-pager .qm-btn { flex: 1 1 0; min-width: 0; }
}
</style>
