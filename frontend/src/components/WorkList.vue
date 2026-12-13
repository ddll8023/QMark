<!-- 作品列表、回收站和编辑入口，切换详情保留当前筛选。 -->
<script setup lang="ts">
import QmButton from "./QmButton.vue"
import { ref, watch } from 'vue'
import { fetchBooks, type BookShelf } from '../api/books'
import { getWork } from '../api/works'
import { useWorks } from '../composables/useWorks'
import { useAuthors, useCatalogRequest } from '../composables/useAuthors'
import QmPagination from './QmPagination.vue'
import QmSelect from './QmSelect.vue'
import WorkDialog from './WorkDialog.vue'
import WorkDetail from './WorkDetail.vue'
import WorkImportDialog from './WorkImportDialog.vue'

const props = defineProps<{ entry: number | null; shelves: BookShelf[]; shelfId: number | null }>()
const emit = defineEmits<{ open: [id: number | null]; author: [id: number]; book: [id: number]; changed: [] }>()
const { filters, data, busy, error, page, pages, reload, apply, saving, selected, clear } = useWorks(props.shelfId)
const { keyword, data: people, page: authorPage, pages: authorPages, error: peopleError } = useAuthors()
const bookName = ref('')
const bookSearch = ref('')
const bookPage = ref(1)
watch(bookSearch, () => { bookPage.value = 1 })
const matches = useCatalogRequest(signal => bookSearch.value.trim()
  ? fetchBooks({keyword: bookSearch.value, page: bookPage.value, pageSize: 20}, signal)
  : Promise.resolve(null), () => [bookSearch.value, bookPage.value])
const author = ref('')
const editing = ref(false)
const importing = ref(false)
const detail = useCatalogRequest(signal => props.entry ? getWork(props.entry, signal) : Promise.resolve(null), () => props.entry)
watch(() => props.entry, () => { editing.value = false; importing.value = false })
function changed() { emit('changed') }
function refresh(id?: number) {
  editing.value = false
  reload()
  changed()
  if (id === props.entry) detail.reload()
  else if (id) emit('open', id)
}
function toggle(id: number) {
  selected.value = selected.value.includes(id) ? selected.value.filter(k => k !== id) : [...selected.value, id]
}
</script>

<template>
  <WorkImportDialog v-if="importing" @close="importing = false" @changed="refresh()" />
  <WorkDialog v-else-if="editing" :work="detail.data.value ?? undefined" :shelves="shelves" :shelf-id="filters.shelf_id"
    @cancel="editing = false" @saved="refresh" />
  <template v-else-if="entry">
    <QmButton @click="emit('open', null)">← 作品列表</QmButton>
    <WorkDetail v-if="detail.data.value" :key="entry" :work="detail.data.value" @author="emit('author', $event)"
      @book="emit('book', $event)" @edit="editing = true" />
    <p v-else-if="detail.error.value" role="alert">{{ detail.error.value }} <QmButton @click="detail.reload()">重试</QmButton></p>
    <p v-else role="status">正在加载作品…</p>
  </template>
  <template v-else>
    <div class="catalog-line">
      <input v-model="filters.keyword" class="qm-input" placeholder="搜索篇名" aria-label="篇名" />
      <QmButton @click="filters.deleted = !filters.deleted">{{ filters.deleted ? '返回作品' : '作品回收站' }}</QmButton>
      <QmButton v-if="!filters.deleted" @click="importing = true">JSON 导入</QmButton>
      <QmButton v-if="!filters.deleted" variant="primary" @click="editing = true">新建作品</QmButton>
    </div>
    <div class="catalog-line">
      <input v-model="filters.kind" class="qm-input" placeholder="类型" aria-label="筛选类型" />
      <input v-model="filters.tag" class="qm-input" placeholder="标签" aria-label="筛选标签" />
      <input v-if="!filters.author_id" v-model="keyword" class="qm-input" placeholder="搜索作者" aria-label="筛选作者" />
      <QmButton v-else @click="filters.author_id = null">{{ author }} ×</QmButton>
      <QmSelect v-if="shelves.length" v-model="filters.shelf_id" searchable aria-label="按专题筛选"
        :options="[{value:null,label:'全部专题'}, ...shelves.map(s => ({value:s.id,label:s.name}))]" />
      <input v-if="!filters.book_id" v-model="bookSearch" class="qm-input" placeholder="搜索收录书籍" aria-label="筛选收录书籍" />
      <QmButton v-else @click="filters.book_id = null">{{ bookName }} ×</QmButton>
      <QmButton variant="text" @click="clear(); keyword = ''; bookSearch = ''">清空筛选</QmButton>
    </div>
    <div v-if="bookSearch.trim()" class="catalog-line">
      <span v-if="matches.error.value" role="alert">{{ matches.error.value }}</span>
      <span v-else-if="matches.data.value?.total === 0">未找到书籍</span>
      <QmButton v-for="b in matches.data.value?.items" :key="b.id"
        @click="filters.book_id = b.id; bookName = b.title; bookSearch = ''">{{ b.title }} #{{ b.id }}</QmButton>
      <QmPagination v-if="matches.data.value && matches.data.value.total > 20" v-model:page="bookPage"
        :total="Math.ceil(matches.data.value.total / 20)" />
    </div>
    <div v-if="keyword.trim()" class="catalog-line">
      <QmButton v-for="p in people?.items" :key="p.id" @click="filters.author_id = p.id; author = p.name; keyword = ''">
        {{ p.name }} {{ p.lifespan }} #{{ p.id }}
      </QmButton>
      <span v-if="peopleError" role="alert">{{ peopleError }}</span>
      <span v-if="people && !people.total">未找到作者</span>
      <QmPagination v-if="authorPages > 1" v-model:page="authorPage" :total="authorPages" />
    </div>
    <div v-if="selected.length" class="catalog-line">
      已选 {{ selected.length }} 篇
      <QmButton v-if="filters.deleted" :disabled="saving" @click="apply('restore', changed)">恢复</QmButton>
      <QmButton :loading="saving" variant="danger" @click="apply(filters.deleted ? 'purge' : 'delete', changed)">
        {{ filters.deleted ? '彻底删除' : '移入回收站' }}
      </QmButton>
    </div>
    <p v-if="error" role="alert">{{ error }} <QmButton @click="reload()">重试</QmButton></p>
    <p v-else-if="busy" role="status">正在加载…</p>
    <p v-else-if="!data?.total">未找到匹配结果</p>
    <div v-for="w in data?.items" :key="w.id" class="catalog-line work-row">
      <QmButton :aria-label="'选择' + w.title" :aria-pressed="selected.includes(w.id)" @click="toggle(w.id)">
        {{ selected.includes(w.id) ? '✓' : '○' }}
      </QmButton>
      <button class="catalog-row" @click="emit('open', w.id)">
        <strong>{{ w.title }}</strong>
        <span>{{ w.authors.map(a => a.name).join('、') }}　{{ w.kind }}　{{ w.tags.join(' · ') }}</span>
      </button>
    </div>
    <QmPagination v-if="pages > 1" v-model:page="page" :total="pages" />
  </template>
</template>
