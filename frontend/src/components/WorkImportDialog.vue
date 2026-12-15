<!-- 批量导入作品弹窗：支持 JSON 粘贴、同名作者显式匹配与分批导入反馈。 -->
<script setup lang="ts">
import { ref } from 'vue'
import { findAuthors, roles, saveAuthor, type Person } from '../api/authors'
import type { AuthorRole } from '../api/books'
import { messageOf } from '../api/client'
import { importWorks, type WorkDraft } from '../api/works'
import QmButton from './QmButton.vue'
import QmSelect from './QmSelect.vue'

const emit = defineEmits<{ close: []; changed: [] }>()
const raw = ref('')
const statusMsg = ref('')
const isError = ref(false)
const items = ref<WorkDraft[]>([])
const busy = ref(false)
const matches = ref(new Map<string, Person[]>())
const chosen = ref(new Map<string, number>())

function setMessage(msg: string, errorFlag = false): void {
  statusMsg.value = msg
  isError.value = errorFlag
}

function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('需要作品或署名对象')
  return Object.fromEntries(Object.entries(value))
}

function parse(value: unknown): WorkDraft {
  const row = record(value)
  if (typeof row.title !== 'string' || !row.title.trim() || typeof row.content !== 'string')
    throw new Error('每篇必须包含 title 和 content 字符串')
  if (row.authors !== undefined && !Array.isArray(row.authors)) throw new Error('authors 必须是数组')
  const authors = (row.authors ?? []).map((item: unknown) => {
    const a = record(typeof item === 'string' ? { name: item } : item)
    if (typeof a.name !== 'string' || !a.name.trim()) throw new Error('署名缺少姓名')
    const role = a.role ?? 'author'
    if (typeof role !== 'string' || !Object.hasOwn(roles, role)) throw new Error('署名角色不正确')
    if (a.id !== undefined && typeof a.id !== 'number') throw new Error('作者编号必须为数字')
    return { name: a.name.trim(), role: role as AuthorRole, id: a.id }
  })
  if (row.tags !== undefined && (!Array.isArray(row.tags) || !row.tags.every((t) => typeof t === 'string')))
    throw new Error('tags 必须是字符串数组')
  return {
    title: row.title,
    authors,
    kind: typeof row.kind === 'string' ? row.kind : '',
    tags: row.tags ?? [],
    shelf_ids: [],
    texts: [{ label: '', source: '', content: row.content }],
  }
}

async function preview(): Promise<void> {
  if (busy.value) return
  busy.value = true
  setMessage('')
  try {
    const values: unknown = JSON.parse(raw.value)
    if (!Array.isArray(values) || !values.length || values.length > 500) {
      throw new Error('请提供 1 至 500 篇的 JSON 数组')
    }
    const drafts = values.map(parse)
    const names = new Set(drafts.flatMap((w) => w.authors.filter((a) => !a.id).map((a) => a.name)))
    matches.value.clear()
    chosen.value.clear()
    for (const name of names) {
      const people: Person[] = []
      for (let page = 1; ; page++) {
        const result = await findAuthors(name, page)
        people.push(...result.items.filter((a) => a.name === name))
        if (page * 30 >= result.total) break
      }
      // 同名新署名跨篇复用必须由用户明确指定，不能靠字符串自动合并。
      if (people.length || drafts.filter((w) => w.authors.some((a) => !a.id && a.name === name)).length > 1) {
        matches.value.set(name, people)
      }
    }
    items.value = drafts
  } catch (reason) {
    setMessage(reason instanceof Error ? reason.message : '预览失败', true)
  } finally {
    busy.value = false
  }
}

async function createPerson(name: string): Promise<void> {
  if (busy.value) return
  busy.value = true
  try {
    const person = await saveAuthor({ name, aliases: '', lifespan: '', bio: '' })
    matches.value.set(name, [...(matches.value.get(name) ?? []), person])
    chosen.value.set(name, person.id)
    setMessage(`已新建作者「${name}」#${person.id}`)
  } catch (reason) {
    setMessage(messageOf(reason, '新建作者失败'), true)
  } finally {
    busy.value = false
  }
}

async function submit(): Promise<void> {
  if (busy.value) return
  busy.value = true
  try {
    const drafts = items.value.map((w) => ({
      ...w,
      authors: w.authors.map((a) => ({ ...a, id: a.id ?? chosen.value.get(a.name) })),
    }))
    const result = await importWorks(drafts)
    emit('changed')
    items.value = result.failed.map((f) => drafts[f.index])
    const failedText = result.failed.map((f) => `${drafts[f.index].title}：${f.reason}`).join('；')
    setMessage(
      `已导入 ${result.imported.length} 篇${failedText ? `；失败：${failedText}` : ''}`,
      result.failed.length > 0,
    )
    raw.value = items.value.length
      ? JSON.stringify(
          items.value.map((w) => ({
            title: w.title,
            kind: w.kind,
            tags: w.tags,
            authors: w.authors,
            content: w.texts[0].content,
          })),
          null,
          2,
        )
      : ''
    items.value = []
  } catch (reason) {
    setMessage(messageOf(reason, '导入失败'), true)
  } finally {
    busy.value = false
  }
}

defineExpose({ busy })
</script>

<template>
  <header class="qm-dialog-head qm-import-head">
    <div class="qm-import-title-wrap">
      <h2>批量导入作品</h2>
      <span v-if="items.length" class="qm-import-count">{{ items.length }} 篇待导入</span>
    </div>
    <QmButton variant="text" size="sm" :disabled="busy" aria-label="关闭" @click="emit('close')">✕</QmButton>
  </header>

  <div class="qm-dialog-body qm-import-body">
    <p v-if="statusMsg" class="qm-import-msg" :class="{ 'is-error': isError }" role="status">
      {{ statusMsg }}
    </p>

    <template v-if="!items.length">
      <p class="qm-import-hint">
        预览后按姓名匹配已有作者；不同人物同名时，请在各篇署名中分别指定 <code>id</code> 与 <code>name</code>。
      </p>
      <textarea
        v-model="raw"
        class="qm-input qm-import-textarea"
        :disabled="busy"
        rows="12"
        placeholder="粘贴作品 JSON 数组，每篇需包含 title 与 content…"
        aria-label="作品 JSON"
      />
    </template>

    <template v-else>
      <section v-if="matches.size" class="qm-import-sec">
        <h3 class="qm-import-sec-title">署名作者匹配</h3>
        <div class="qm-import-list">
          <div v-for="[name, people] in matches" :key="name" class="qm-import-match-row">
            <span class="qm-import-match-name">{{ name }}</span>
            <div class="qm-import-match-ops">
              <QmSelect
                v-if="people.length"
                :model-value="chosen.get(name)"
                :aria-label="`匹配作者 ${name}`"
                :options="people.map((p) => ({ value: p.id, label: `${p.name}${p.lifespan ? ` ${p.lifespan}` : ''} #${p.id}` }))"
                :disabled="busy"
                @update:model-value="(id) => id !== undefined && chosen.set(name, id)"
              />
              <QmButton v-if="!chosen.has(name)" size="sm" :disabled="busy" @click="createPerson(name)">
                新建作者并共用
              </QmButton>
            </div>
          </div>
        </div>
      </section>

      <section class="qm-import-sec">
        <h3 class="qm-import-sec-title">待导入篇目（{{ items.length }}）</h3>
        <div class="qm-import-list">
          <div v-for="(w, i) in items" :key="i" class="qm-import-preview-row">
            <div class="qm-import-preview-head">
              <strong>{{ w.title }}</strong>
              <span v-if="w.kind" class="qm-badge">{{ w.kind }}</span>
              <span class="qm-import-preview-authors">{{ w.authors.map((a) => a.name).join('、') || '未署作者' }}</span>
            </div>
            <p class="qm-import-preview-snippet">{{ w.texts[0].content.slice(0, 60) }}</p>
          </div>
        </div>
      </section>
    </template>
  </div>

  <footer class="qm-dialog-actions qm-import-foot">
    <QmButton v-if="items.length" size="sm" :disabled="busy" @click="items = []">← 修改原文</QmButton>
    <span class="qm-spacer" />
    <QmButton size="sm" :disabled="busy" @click="emit('close')">取消</QmButton>
    <QmButton v-if="!items.length" variant="primary" size="sm" :loading="busy" :disabled="!raw.trim()" @click="preview">
      解析并预览
    </QmButton>
    <QmButton
      v-else
      variant="primary"
      size="sm"
      :disabled="chosen.size !== matches.size"
      :loading="busy"
      @click="submit"
    >
      导入 {{ items.length }} 篇
    </QmButton>
  </footer>
</template>

<style scoped>
.qm-import-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--line);
}
.qm-import-title-wrap {
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.qm-import-count {
  font-size: 11.5px;
  color: var(--text-3);
  font-variant-numeric: tabular-nums;
}
.qm-import-body {
  padding-top: 14px;
  padding-bottom: 4px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.qm-import-msg {
  margin: 0;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  background: var(--ok-soft);
  color: var(--ok);
  font-size: 12px;
}
.qm-import-msg.is-error {
  background: rgba(215, 0, 21, 0.08);
  color: var(--danger);
}
.qm-import-hint {
  margin: 0;
  font-size: 12px;
  color: var(--text-2);
}
.qm-import-hint code {
  font-family: var(--mono);
  font-size: 11.5px;
  padding: 1px 4px;
  border-radius: 4px;
  background: var(--chip);
}
.qm-import-textarea {
  width: 100%;
  height: auto;
  min-height: 240px;
  padding: 10px 12px;
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.65;
  resize: vertical;
}
.qm-import-sec {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.qm-import-sec-title {
  margin: 0;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--text-3);
}
.qm-import-list {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow: hidden;
  background: var(--surface);
}
.qm-import-match-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--line);
}
.qm-import-match-row:last-child { border-bottom: 0; }
.qm-import-match-name {
  font-size: 13px;
  font-weight: 600;
}
.qm-import-match-ops {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.qm-import-preview-row {
  padding: 9px 12px;
  border-bottom: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.qm-import-preview-row:last-child { border-bottom: 0; }
.qm-import-preview-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13px;
}
.qm-import-preview-authors {
  font-size: 12px;
  color: var(--text-2);
}
.qm-import-preview-snippet {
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
.qm-import-foot {
  padding-top: 14px;
  border-top: 1px solid var(--line);
  margin-top: 12px;
}
.qm-spacer { flex: 1; }

@media (max-width: 767px) {
  /* 署名匹配行改为上下堆叠：作者名在上，下拉与新建按钮占满整行 */
  .qm-import-match-row { flex-direction: column; align-items: stretch; gap: 6px; padding: 10px 12px; }
  .qm-import-match-ops { width: 100%; }
  .qm-import-match-ops .qm-select { flex: 1 1 140px; min-width: 0; }
  .qm-import-textarea { min-height: 180px; }
  .qm-import-foot { flex-wrap: wrap; gap: 8px; }
}
</style>
