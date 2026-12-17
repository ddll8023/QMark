<!-- 作品新建、编辑及 JSON 批量导入：居中弹窗，新建时在表单录入与 JSON 导入间切换；JSON 导入支持粘贴或选择、拖入 .json 文件。 -->
<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { findAuthors, roles, saveAuthor, type Person } from '../api/authors'
import type { AuthorRole, BookAuthorInput, BookShelf } from '../api/books'
import { messageOf } from '../api/client'
import { importWorks, saveWork, type Version, type WorkDetail, type WorkDraft } from '../api/works'
import { requestConfirm } from '../composables/useConfirm'
import { useFileDrop } from '../composables/useFileDrop'
import { pushToast } from '../composables/useToast'
import AuthorPicker from './AuthorPicker.vue'
import QmButton from './QmButton.vue'
import QmSegmented from './QmSegmented.vue'
import QmSelect from './QmSelect.vue'

const props = withDefaults(
  defineProps<{
    open: boolean
    work?: WorkDetail | null
    shelves: BookShelf[]
    defaultShelfId?: number | null
  }>(),
  { work: null, defaultShelfId: null },
)

const emit = defineEmits<{ close: []; saved: [id: number]; imported: []; changed: [] }>()

const isEdit = computed(() => props.work !== null)
const mode = ref<'form' | 'json'>('form')
const WORK_ENTRY_MODE_OPTIONS: { value: 'form' | 'json'; label: string; id: string; controls: string }[] = [
  { value: 'form', label: '表单录入', id: 'qm-work-mode-form', controls: 'qm-work-dialog-mode-panel' },
  { value: 'json', label: 'JSON 导入', id: 'qm-work-mode-json', controls: 'qm-work-dialog-mode-panel' },
]
const busy = ref(false)
const localError = ref('')
const titleRef = ref<HTMLInputElement | null>(null)
const dialogRef = ref<HTMLElement | null>(null)
/** JSON 文件只读取到编辑区，解析与作者匹配仍走现有「解析并预览」。 */
const reading = ref(false)
const jsonFileName = ref('')
const JSON_MAX_BYTES = 5 * 1024 * 1024

const title = ref('')
const kind = ref('')
const tagsText = ref('')
const authors = ref<BookAuthorInput[]>([])
const selectedShelfIds = ref<number[]>([])
const texts = ref<Version[]>([blank()])
const index = ref(0)
const VERSION_OPTIONS = computed(() => texts.value.map((text, versionIndex) => ({
  value: versionIndex,
  label: text.label || `正文 ${versionIndex + 1}`,
  id: `qm-work-form-version-tab-${versionIndex}`,
  controls: 'qm-work-form-version-panel',
})))

function selectVersionIndex(nextIndex: number | null): void {
  if (nextIndex !== null && nextIndex >= 0 && nextIndex < texts.value.length) index.value = nextIndex
}

const jsonRaw = ref('')
const previewItems = ref<WorkDraft[]>([])
const matches = ref(new Map<string, Person[]>())
const chosen = ref(new Map<string, number>())
const matching = ref(false)

const JSON_TEMPLATE = `[
  {
    "title": "静夜思",
    "kind": "五言绝句",
    "authors": [
      { "name": "李白", "role": "author" }
    ],
    "tags": ["唐诗"],
    "content": "床前明月光，疑是地上霜。举头望明月，低头思故乡。"
  }
]`

/** 当前版本是否已被书籍目录引用：引用中的版本不允许直接移除。 */
const referenced = computed(() => {
  const current = texts.value[index.value]
  return Boolean(current?.id && props.work?.sources.some((s) => s.text_id === current.id))
})

function blank(): Version {
  return { label: '', source: '', content: '' }
}

function resetForm(work: WorkDetail | null): void {
  localError.value = ''
  mode.value = 'form'
  jsonRaw.value = ''
  jsonFileName.value = ''
  reading.value = false
  previewItems.value = []
  matches.value.clear()
  chosen.value.clear()
  if (!work) {
    title.value = ''
    kind.value = ''
    tagsText.value = ''
    authors.value = []
    selectedShelfIds.value = props.defaultShelfId ? [props.defaultShelfId] : []
    texts.value = [blank()]
    index.value = 0
    return
  }
  title.value = work.title
  kind.value = work.kind
  tagsText.value = work.tags.join('，')
  authors.value = work.authors.map(({ id, name, role }) => ({ id, name, role }))
  selectedShelfIds.value = [...work.shelf_ids]
  // 作品详情按契约至少有一版本；接口异常返回空数组时回落空草稿，避免模板解引用 texts[index] 崩溃。
  texts.value = work.texts.length
    ? work.texts.map((t) => ({ id: t.id, label: t.label, source: t.source, content: t.content }))
    : [blank()]
  index.value = 0
}

watch(
  () => [props.open, props.work] as const,
  ([open, work]) => {
    if (!open) return
    resetForm(work)
    nextTick(() => titleRef.value?.focus())
  },
  { immediate: true },
)

function toggleShelfSelection(id: number): void {
  selectedShelfIds.value = selectedShelfIds.value.includes(id)
    ? selectedShelfIds.value.filter((x) => x !== id)
    : [...selectedShelfIds.value, id]
}

function addVersion(): void {
  texts.value.push(blank())
  index.value = texts.value.length - 1
  localError.value = ''
}

async function removeVersion(): Promise<void> {
  if (referenced.value) {
    localError.value = '该版本已被书籍收录，请先从目录解除引用'
    return
  }
  const ok = await requestConfirm({
    title: '移除文本版本',
    description: '保存后该版本的正文无法恢复。',
    danger: true,
    confirmLabel: '移除',
  })
  if (!ok) return
  texts.value.splice(index.value, 1)
  index.value = 0
  localError.value = ''
}

function requestClose(): void {
  if (busy.value) return
  emit('close')
}

function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('需要作品对象')
  return value as Record<string, unknown>
}

/** 解析单篇作品 JSON：title 与 content 必填，署名支持字符串简写，角色默认著者。 */
function parseWork(value: unknown): WorkDraft {
  const row = record(value)
  if (typeof row.title !== 'string' || !row.title.trim()) throw new Error('每篇必须包含非空 title')
  if (typeof row.content !== 'string') throw new Error('每篇必须包含 content 字符串')
  if (row.authors !== undefined && !Array.isArray(row.authors)) throw new Error('authors 必须是数组')
  const parsedAuthors: BookAuthorInput[] = (row.authors ?? []).map((item: unknown) => {
    if (typeof item === 'string') {
      const name = item.trim()
      if (!name) throw new Error('署名缺少姓名')
      return { name, role: 'author' as AuthorRole }
    }
    const a = record(item)
    if (typeof a.name !== 'string' || !a.name.trim()) throw new Error('署名缺少姓名')
    const role = a.role ?? 'author'
    if (typeof role !== 'string' || !Object.hasOwn(roles, role)) throw new Error('署名角色不正确')
    if (a.id !== undefined && typeof a.id !== 'number') throw new Error('作者编号必须为数字')
    return a.id !== undefined
      ? { id: a.id, name: a.name.trim(), role: role as AuthorRole }
      : { name: a.name.trim(), role: role as AuthorRole }
  })
  if (row.tags !== undefined && (!Array.isArray(row.tags) || !row.tags.every((t) => typeof t === 'string')))
    throw new Error('tags 必须是字符串数组')
  return {
    title: row.title.trim(),
    kind: typeof row.kind === 'string' ? row.kind : '',
    authors: parsedAuthors,
    tags: row.tags ?? [],
    shelf_ids: [],
    texts: [{ label: '', source: '', content: row.content }],
  }
}

/** 解析 JSON 并按姓名探测已有作者：库中同名或跨篇共用的署名需用户显式指定人物。 */
async function previewWorks(): Promise<void> {
  if (matching.value || busy.value) return
  const raw = jsonRaw.value.trim()
  if (!raw) {
    localError.value = '请先粘贴 JSON 内容'
    return
  }
  localError.value = ''
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch {
    localError.value = 'JSON 格式解析失败，请检查括号与引号'
    return
  }
  const values = Array.isArray(parsed) ? parsed : [parsed]
  if (!values.length || values.length > 500) {
    localError.value = '请提供 1 至 500 篇作品'
    return
  }
  matching.value = true
  try {
    const drafts = values.map(parseWork)
    const nameCounts = new Map<string, number>()
    for (const draft of drafts) {
      const names = new Set(draft.authors.filter((a) => a.id === undefined).map((a) => a.name))
      for (const name of names) nameCounts.set(name, (nameCounts.get(name) ?? 0) + 1)
    }
    matches.value.clear()
    chosen.value.clear()
    for (const name of nameCounts.keys()) {
      const people: Person[] = []
      for (let page = 1; ; page++) {
        const result = await findAuthors(name, page)
        people.push(...result.items.filter((a) => a.name === name))
        if (page * 30 >= result.total) break
      }
      // 与书目导入一致：同名新署名跨篇复用必须由用户明确指定，不靠字符串自动合并。
      if (people.length || (nameCounts.get(name) ?? 0) > 1) matches.value.set(name, people)
    }
    previewItems.value = drafts
  } catch (reason) {
    localError.value = reason instanceof Error ? reason.message : '预览失败'
  } finally {
    matching.value = false
  }
}

/** 新建人物并选定为当前姓名的共用作者，避免同名署名被静默拆成多个人物。 */
async function createPerson(name: string): Promise<void> {
  if (matching.value || busy.value) return
  matching.value = true
  localError.value = ''
  try {
    const person = await saveAuthor({ name, aliases: '', lifespan: '', bio: '' })
    matches.value.set(name, [...(matches.value.get(name) ?? []), person])
    chosen.value.set(name, person.id)
  } catch (reason) {
    localError.value = messageOf(reason, '新建作者失败')
  } finally {
    matching.value = false
  }
}

/** 返回 JSON 编辑态并丢弃预览；原文保留供修改。 */
function backToRaw(): void {
  previewItems.value = []
  matches.value.clear()
  chosen.value.clear()
  localError.value = ''
}

function fillTemplate(): void {
  backToRaw()
  jsonRaw.value = JSON_TEMPLATE
}

/** 读取 .json 文件文本到编辑区；清空已解析预览，避免新旧数据叠在一起。 */
async function loadJsonFile(file: File): Promise<void> {
  localError.value = ''
  if (!file.name.toLowerCase().endsWith('.json')) {
    localError.value = '仅支持导入 .json 文件'
    return
  }
  if (file.size > JSON_MAX_BYTES) {
    localError.value = `文件过大（${(file.size / 1024 / 1024).toFixed(1)} MB），上限 5 MB`
    return
  }
  reading.value = true
  try {
    const text = await file.text()
    if (!text.trim()) {
      localError.value = '文件内容为空'
      return
    }
    backToRaw()
    jsonRaw.value = text
    jsonFileName.value = file.name
  } catch {
    localError.value = '读取文件失败，请确认文件为 UTF-8 编码的 JSON'
  } finally {
    reading.value = false
  }
}

async function onJsonFileSelected(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try {
    await loadJsonFile(file)
  } finally {
    input.value = ''
  }
}

/** 拖入窗口的 JSON 文件：只取第一个，其余忽略。 */
const { dragging } = useFileDrop({
  target: dialogRef,
  isBusy: () => busy.value || reading.value || isEdit.value,
  onFiles: (files) => {
    const file = files.find((f) => f.name.toLowerCase().endsWith('.json'))
    if (!file) {
      localError.value = '仅支持导入 .json 文件'
      return
    }
    return loadJsonFile(file)
  },
})

async function submit(): Promise<void> {
  if (busy.value) return
  localError.value = ''

  if (mode.value === 'json') {
    if (!previewItems.value.length) return
    busy.value = true
    try {
      const drafts = previewItems.value.map((w) => ({
        ...w,
        authors: w.authors.map((a) => (a.id !== undefined ? a : { ...a, id: chosen.value.get(a.name) })),
      }))
      const result = await importWorks(drafts)
      if (result.imported.length) emit('changed')
      if (result.failed.length) {
        const failedDrafts = result.failed.map((f) => drafts[f.index])
        const failedText = result.failed
          .map((f) => `${drafts[f.index]?.title ?? '作品'}：${f.reason}`)
          .join('；')
        // 只把失败项写回原文供修正重试，避免重复导入已成功篇目。
        jsonRaw.value = JSON.stringify(
          failedDrafts.map((w) => ({
            title: w.title,
            kind: w.kind,
            tags: w.tags,
            authors: w.authors,
            content: w.texts[0]?.content ?? '',
          })),
          null,
          2,
        )
        previewItems.value = []
        matches.value.clear()
        chosen.value.clear()
        localError.value = result.imported.length
          ? `已导入 ${result.imported.length} 篇；以下 ${result.failed.length} 篇失败，已保留原文可修正后重试：${failedText}`
          : `导入失败：${failedText}`
        return
      }
      pushToast({ message: `已导入 ${result.imported.length} 篇作品` })
      emit('imported')
      return
    } catch (reason) {
      localError.value = messageOf(reason, '导入失败')
      return
    } finally {
      busy.value = false
    }
  }

  const trimmedTitle = title.value.trim()
  if (!trimmedTitle) {
    localError.value = '篇名不能为空'
    titleRef.value?.focus()
    return
  }

  const draft: WorkDraft = {
    id: props.work?.id,
    title: trimmedTitle,
    kind: kind.value.trim(),
    authors: authors.value,
    tags: tagsText.value.split(/[,，、;；]/).map((s) => s.trim()).filter(Boolean),
    shelf_ids: [...selectedShelfIds.value],
    texts: texts.value.map((t) => ({ ...t })),
  }
  busy.value = true
  try {
    const saved = await saveWork(draft)
    pushToast({ message: props.work ? '已保存修改' : '已创建作品' })
    emit('saved', saved.id)
  } catch (reason) {
    localError.value = messageOf(reason, '作品保存失败')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim" @mousedown.self="requestClose">
      <form
        ref="dialogRef"
        class="qm-dialog qm-work-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="qm-work-dialog-title"
        @submit.prevent="submit"
        @keydown.esc.stop="requestClose"
      >
        <div class="qm-dialog-head qm-work-dialog-head">
          <h2 id="qm-work-dialog-title">{{ isEdit ? '编辑作品' : '新建作品' }}</h2>
          <QmSegmented
            v-if="!isEdit"
            v-model="mode"
            :options="WORK_ENTRY_MODE_OPTIONS"
            mode="tabs"
            label="录入方式"
            id="qm-work-mode-tabs"
            density="compact"
            fit="content"
          />
        </div>

        <div
          v-if="mode === 'json'"
          id="qm-work-dialog-mode-panel"
          class="qm-dialog-body qm-work-dialog-body"
          :role="!isEdit ? 'tabpanel' : undefined"
          :aria-labelledby="!isEdit ? 'qm-work-mode-json' : undefined"
        >
          <template v-if="!previewItems.length">
            <div class="qm-work-json-bar">
              <span class="qm-field-hint">支持单个作品对象或作品对象数组，title 与 content 必填</span>
              <QmButton variant="text" size="sm" :disabled="busy" @click="fillTemplate">填入示例</QmButton>
            </div>
            <textarea
              v-model="jsonRaw"
              class="qm-input qm-work-textarea-lg"
              rows="12"
              placeholder="粘贴作品 JSON 数组或对象，已有作者可只写 name，预览时匹配人物或新建"
              aria-label="作品 JSON"
            />
            <div class="qm-work-json-foot">
              <span class="qm-field-hint">
                {{ jsonFileName ? `已载入 ${jsonFileName}，点击「解析并预览」继续` : '也可将 .json 文件直接拖入本窗口' }}
              </span>
              <label class="qm-file-pick">
                <span class="qm-btn text qm-btn-sm">{{ reading ? '读取中…' : '选择文件' }}</span>
                <input
                  type="file"
                  accept=".json,application/json"
                  hidden
                  :disabled="busy || reading"
                  @change="onJsonFileSelected"
                />
              </label>
            </div>
          </template>

          <template v-else>
            <p class="qm-work-import-hint">
              预览后按姓名匹配已有作者；已有同名作者或跨篇共用的姓名须在匹配行指定人物，不同人物同名请在 JSON 中直接填写
              <code>id</code> 与 <code>name</code>。
            </p>
            <section v-if="matches.size" class="qm-work-import-sec">
              <h3 class="qm-work-import-title">署名作者匹配</h3>
              <div class="qm-work-import-list">
                <div v-for="[name, people] in matches" :key="name" class="qm-work-match-row">
                  <span class="qm-work-match-name">{{ name }}</span>
                  <div class="qm-work-match-ops">
                    <QmSelect
                      v-if="people.length"
                      :model-value="chosen.get(name)"
                      :aria-label="`匹配作者 ${name}`"
                      :disabled="matching || busy"
                      :options="people.map((p) => ({ value: p.id, label: `${p.name}${p.lifespan ? ` ${p.lifespan}` : ''} #${p.id}` }))"
                      @update:model-value="(id) => id !== undefined && chosen.set(name, id)"
                    />
                    <QmButton
                      v-if="!chosen.has(name)"
                      size="sm"
                      :disabled="matching || busy"
                      @click="createPerson(name)"
                    >新建作者并共用</QmButton>
                  </div>
                </div>
              </div>
            </section>
            <section class="qm-work-import-sec">
              <h3 class="qm-work-import-title">待导入作品（{{ previewItems.length }}）</h3>
              <div class="qm-work-import-list">
                <div v-for="(w, i) in previewItems" :key="i" class="qm-work-preview-row">
                  <div class="qm-work-preview-head">
                    <strong>{{ w.title }}</strong>
                    <span v-if="w.kind" class="qm-badge">{{ w.kind }}</span>
                    <span class="qm-work-preview-authors">{{ w.authors.map((a) => a.name).join('、') || '未署作者' }}</span>
                  </div>
                  <p class="qm-work-preview-snippet">{{ w.texts[0].content.slice(0, 60) }}</p>
                </div>
              </div>
            </section>
          </template>
        </div>

        <div
          v-else
          id="qm-work-dialog-mode-panel"
          class="qm-dialog-body qm-work-dialog-body"
          :role="!isEdit ? 'tabpanel' : undefined"
          :aria-labelledby="!isEdit ? 'qm-work-mode-form' : undefined"
        >
          <label class="qm-field">
            <span class="qm-field-label">篇名 *</span>
            <input
              ref="titleRef"
              v-model="title"
              class="qm-input"
              maxlength="255"
              placeholder="输入篇名（唯一必填项）"
            />
          </label>

          <AuthorPicker v-model="authors" />

          <div v-if="props.shelves.length" class="qm-field">
            <span class="qm-field-label">归入专题书架（可多选）</span>
            <div class="qm-shelf-checks">
              <button
                v-for="sh in props.shelves"
                :key="sh.id"
                type="button"
                class="qm-shelf-check-chip"
                :class="{ active: selectedShelfIds.includes(sh.id) }"
                :aria-pressed="selectedShelfIds.includes(sh.id)"
                @click="toggleShelfSelection(sh.id)"
              >{{ sh.name }}</button>
            </div>
          </div>

          <div class="qm-work-grid-2">
            <label class="qm-field">
              <span class="qm-field-label">类型</span>
              <input v-model="kind" class="qm-input" placeholder="如：五言绝句、散文、论文" maxlength="64" />
            </label>
            <label class="qm-field">
              <span class="qm-field-label">标签（逗号分隔，可选）</span>
              <input v-model="tagsText" class="qm-input" placeholder="如：唐代, 校注" />
            </label>
          </div>

          <section class="qm-field qm-work-versions">
            <div class="qm-work-versions-head">
              <span class="qm-field-label">文本版本（{{ texts.length }}）</span>
              <QmButton variant="text" size="sm" :disabled="busy" @click="addVersion">＋ 文本版本</QmButton>
            </div>
            <QmSegmented
              v-if="texts.length > 1 && texts.length <= 4"
              :model-value="index"
              :options="VERSION_OPTIONS"
              mode="tabs"
              label="切换文本版本"
              id="qm-work-form-version-tabs"
              fit="content"
            />
            <QmSelect
              v-else-if="texts.length > 4"
              :model-value="index"
              :options="VERSION_OPTIONS"
              aria-label="切换文本版本"
              @update:model-value="selectVersionIndex"
            />
            <span v-else class="qm-badge qm-work-version-single">{{ texts[0]?.label || '正文 1' }}</span>
            <div
              id="qm-work-form-version-panel"
              class="qm-work-grid-2"
              :role="texts.length > 1 && texts.length <= 4 ? 'tabpanel' : 'region'"
              :aria-labelledby="texts.length > 1 && texts.length <= 4 ? `qm-work-form-version-tab-${index}` : undefined"
              :aria-label="texts.length === 1 || texts.length > 4 ? '当前文本版本属性' : undefined"
            >
              <label class="qm-field">
                <span class="qm-field-label">版本名（可选）</span>
                <input v-model="texts[index].label" class="qm-input" placeholder="如：初稿、校注本" maxlength="191" />
              </label>
              <label class="qm-field">
                <span class="qm-field-label">文本出处</span>
                <input v-model="texts[index].source" class="qm-input" placeholder="如：《李太白全集》卷一" maxlength="512" />
              </label>
            </div>
            <p v-if="referenced" class="qm-work-version-note">此版本已被书籍收录，修改将同步到引用它的书籍。</p>
            <label class="qm-field">
              <span class="qm-field-label">正文 *</span>
              <textarea
                v-model="texts[index].content"
                class="qm-input qm-work-textarea"
                rows="10"
                placeholder="纯文本或 Markdown"
              />
            </label>
            <div v-if="texts.length > 1" class="qm-work-version-foot">
              <QmButton variant="text" size="sm" :disabled="busy" @click="removeVersion">移除当前版本</QmButton>
            </div>
          </section>
        </div>

        <p class="qm-dialog-msg" role="alert">{{ localError }}</p>

        <div class="qm-dialog-actions">
          <QmButton
            v-if="mode === 'json' && previewItems.length"
            variant="text"
            size="md"
            :disabled="matching || busy"
            @click="backToRaw"
          >← 修改原文</QmButton>
          <span class="qm-spacer" />
          <QmButton variant="secondary" size="md" :disabled="busy" @click="requestClose">取消</QmButton>
          <QmButton
            v-if="mode === 'json' && !previewItems.length"
            type="button"
            variant="primary"
            size="md"
            :loading="matching"
            :disabled="!jsonRaw.trim()"
            @click="previewWorks"
          >解析并预览</QmButton>
          <QmButton
            v-else
            type="submit"
            variant="primary"
            size="md"
            :loading="busy"
            :disabled="mode === 'json' && chosen.size !== matches.size"
          >
            {{ mode === 'json' ? `导入 ${previewItems.length} 篇` : isEdit ? '保存修改' : '创建作品' }}
          </QmButton>
        </div>

        <div v-if="dragging" class="qm-work-drop" aria-hidden="true">
          <strong>松开鼠标导入 JSON</strong>
          <span class="qm-muted">支持 .json</span>
        </div>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>

.qm-work-dialog {
  position: relative;
  width: min(720px, calc(100vw - 24px));
  max-height: min(90vh, 840px);
  display: flex;
  flex-direction: column;
}

.qm-work-json-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin: 0;
}

.qm-file-pick {
  cursor: pointer;
}

.qm-work-drop {
  position: absolute;
  inset: 0;
  z-index: 5;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border: 1.5px dashed var(--accent);
  border-radius: var(--radius);
  background: color-mix(in srgb, var(--surface) 92%, transparent);
  pointer-events: none;
}

.qm-work-dialog-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.qm-work-dialog-body {
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.qm-work-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.qm-shelf-checks {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.qm-shelf-check-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--line-strong, var(--border));
  background: var(--surface-2, var(--surface));
  color: var(--text-2);
  font-size: 12.5px;
  cursor: pointer;
}

.qm-shelf-check-chip.active {
  background: var(--accent-soft);
  border-color: var(--accent);
  color: var(--accent);
  font-weight: 500;
}

.qm-work-versions {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-2);
  padding: 10px 12px 4px;
}

.qm-work-versions-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.qm-work-versions-head .qm-field-label {
  margin-bottom: 0;
}

.qm-work-version-note {
  margin: 0;
  font-size: 12px;
  color: var(--text-2);
}

.qm-work-version-foot {
  display: flex;
  justify-content: flex-end;
  padding: 0 0 6px;
}

.qm-work-textarea,
.qm-work-textarea-lg {
  resize: vertical;
  min-height: 76px;
  font-family: inherit;
  line-height: 1.6;
}

.qm-work-textarea-lg {
  font-family: var(--mono);
  font-size: 12px;
}

.qm-work-json-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.qm-work-import-hint {
  margin: 0;
  font-size: 12px;
  color: var(--text-2);
}

.qm-work-import-hint code {
  font-family: var(--mono);
  font-size: 11.5px;
  padding: 1px 4px;
  border-radius: 4px;
  background: var(--chip);
}

.qm-work-import-sec {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.qm-work-import-title {
  margin: 0;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--text-3);
}

.qm-work-import-list {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow: hidden;
  background: var(--surface);
}

.qm-work-match-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--line);
}

.qm-work-match-row:last-child { border-bottom: 0; }

.qm-work-match-name {
  font-size: 13px;
  font-weight: 600;
}

.qm-work-match-ops {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.qm-work-preview-row {
  padding: 9px 12px;
  border-bottom: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.qm-work-preview-row:last-child { border-bottom: 0; }

.qm-work-preview-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13px;
}

.qm-work-preview-authors {
  font-size: 12px;
  color: var(--text-2);
}

.qm-work-preview-snippet {
  margin: 0;
  font-size: 12px;
  color: var(--text-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qm-badge {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--chip);
  color: var(--text-2);
}

.qm-field-hint {
  font-size: 12px;
  color: var(--text-3);
}

@media (max-width: 767px) {
  /* 弹窗贴视口底部安全区，头部与动作区在小屏允许换行 */
  .qm-work-dialog { max-height: calc(100dvh - 24px - env(safe-area-inset-bottom)); }
  .qm-work-dialog-head { flex-wrap: wrap; gap: 8px; }
  .qm-dialog-actions { flex-wrap: wrap; padding: 14px; }
  .qm-work-json-bar { flex-wrap: wrap; }
  /* 署名匹配行上下堆叠：作者名在上，下拉与新建按钮占满整行 */
  .qm-work-match-row { flex-direction: column; align-items: stretch; gap: 6px; padding: 10px 12px; }
  .qm-work-match-ops { width: 100%; }
  .qm-work-match-ops .qm-select { flex: 1 1 140px; min-width: 0; }
}

@media (max-width: 640px) {
  .qm-work-grid-2 {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
