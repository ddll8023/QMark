<!-- 解析作品数组并显式匹配人物，部分失败时只保留失败项。 -->
<script setup lang="ts">
import QmButton from "./QmButton.vue"
import { ref } from 'vue'
import { importWorks, type WorkDraft } from '../api/works'
import { findAuthors, roles, saveAuthor, type Person } from '../api/authors'
import { messageOf } from '../api/client'
import type { AuthorRole } from '../api/books'
import QmSelect from './QmSelect.vue'

const emit = defineEmits<{ close: []; changed: [] }>()
const raw = ref('')
const error = ref('')
const items = ref<WorkDraft[]>([])
const busy = ref(false)
const matches = ref(new Map<string, Person[]>())
const chosen = ref(new Map<string, number>())
const example = '[{"title":"静夜思","authors":["李白"],"kind":"诗","content":"床前明月光…"}]'
function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('需要作品或署名对象')
  return Object.fromEntries(Object.entries(value))
}
function parse(value: unknown): WorkDraft {
  const row = record(value)
  if (typeof row.title !== 'string' || !row.title.trim() || typeof row.content !== 'string')
    throw new Error('每篇必须包含 title 和 content 字符串')
  if (row.authors !== undefined && !Array.isArray(row.authors)) throw new Error('authors 必须是数组')
  const authors = (row.authors ?? []).map((value: unknown) => {
    const a = record(typeof value === 'string' ? { name: value } : value)
    if (typeof a.name !== 'string' || !a.name.trim()) throw new Error('署名缺少姓名')
    const role = a.role ?? 'author'
    if (typeof role !== 'string' || !Object.hasOwn(roles, role)) throw new Error('署名角色不正确')
    if (a.id !== undefined && typeof a.id !== 'number') throw new Error('作者编号必须为数字')
    return { name: a.name.trim(), role: role as AuthorRole, id: a.id }
  })
  if (row.tags !== undefined && (!Array.isArray(row.tags) || !row.tags.every(t => typeof t === 'string')))
    throw new Error('tags 必须是字符串数组')
  return { title: row.title, authors, kind: typeof row.kind === 'string' ? row.kind : '',
    tags: row.tags ?? [], shelf_ids: [], texts: [{ label: '', source: '', content: row.content }] }
}
async function preview() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const values: unknown = JSON.parse(raw.value)
    if (!Array.isArray(values) || !values.length || values.length > 500) throw new Error('请提供 1 至 500 篇的 JSON 数组')
    const drafts = values.map(parse)
    const names = new Set(drafts.flatMap(w => w.authors.filter(a => !a.id).map(a => a.name)))
    matches.value.clear()
    chosen.value.clear()
    for (const name of names) {
      const people: Person[] = []
      for (let page = 1; ; page++) {
        const result = await findAuthors(name, page)
        people.push(...result.items.filter(a => a.name === name))
        if (page * 30 >= result.total) break
      }
      // 同名新署名跨篇复用必须由用户明确指定，不能靠字符串自动合并。
      if (people.length || drafts.filter(w => w.authors.some(a => !a.id && a.name === name)).length > 1) {
        matches.value.set(name, people)
      }
    }
    items.value = drafts
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '预览失败'
  } finally {
    busy.value = false
  }
}
async function createPerson(name: string) {
  if (busy.value) return
  busy.value = true
  try {
    const person = await saveAuthor({name, aliases: '', lifespan: '', bio: ''})
    matches.value.set(name, [...(matches.value.get(name) ?? []), person])
    chosen.value.set(name, person.id)
    error.value = '已新建作者 ' + name + ' #' + person.id
  } catch (reason) {
    error.value = messageOf(reason, '新建作者失败')
  } finally {
    busy.value = false
  }
}
async function submit() {
  if (busy.value) return
  busy.value = true
  try {
    const drafts = items.value.map(w => ({...w, authors: w.authors.map(a =>
      ({ ...a, id: a.id ?? chosen.value.get(a.name) }))}))
    const result = await importWorks(drafts)
    emit('changed')
    items.value = result.failed.map(f => drafts[f.index])
    error.value = '已导入 ' + result.imported.length + ' 篇。' + result.failed.map(f =>
      drafts[f.index].title + '：' + f.reason).join('；')
    raw.value = items.value.length ? JSON.stringify(items.value.map(w => ({
      title:w.title, kind:w.kind, tags:w.tags, authors:w.authors, content:w.texts[0].content,
    })), null, 2) : ''
    items.value = []
  } catch (reason) {
    error.value = messageOf(reason, '导入失败')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="catalog-form">
    <div class="catalog-line">
      <h2>批量导入作品</h2>
      <QmButton :disabled="busy" @click="emit('close')">返回列表</QmButton>
      <QmButton v-if="items.length" :disabled="busy" @click="items = []">修改原文</QmButton>
      <QmButton v-if="!items.length" variant="primary" :loading="busy" @click="preview">预览</QmButton>
      <QmButton v-else variant="primary" :disabled="chosen.size !== matches.size" :loading="busy" @click="submit">导入 {{ items.length }} 篇</QmButton>
    </div>
    <p v-if="error" role="status">{{ error }}</p>
    <template v-if="!items.length">
      <code>{{ example }}</code>
      <p>预览后按姓名匹配作者。不同人物同名时，请在各篇署名中分别指定 id 和 name。</p>
      <textarea v-model="raw" class="qm-input" :disabled="busy" rows="14" aria-label="作品 JSON" />
    </template>
    <template v-if="items.length">
      <div v-for="[name, people] in matches" :key="name" class="catalog-line">
        <span>{{ name }} · 本批同名署名</span>
        <QmSelect v-if="people.length" :model-value="chosen.get(name)" :aria-label="'匹配作者' + name"
          :options="people.map(p => ({value:p.id, label:p.name + ' ' + p.lifespan + ' #' + p.id}))"
          :disabled="busy" @update:model-value="id => chosen.set(name, id)" />
        <QmButton v-if="!chosen.has(name)" :disabled="busy" @click="createPerson(name)">立即新建一位作者并共用</QmButton>
      </div>
    </template>
    <p v-for="(w,i) in items" :key="i">{{ w.title }} · {{ w.authors.map(a => a.name).join('、') }} · {{ w.texts[0].content.slice(0,40) }}</p>
  </section>
</template>
