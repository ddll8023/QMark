<!-- 作者列表与资料页，详情位置由书库导航持有。 -->
<script setup lang="ts">
import QmButton from "./QmButton.vue"
import { ref, watch } from 'vue'
import AuthorDialog from './AuthorDialog.vue'
import AuthorDetail from './AuthorDetail.vue'
import { getAuthor } from '../api/authors'
import { useCatalogRequest } from '../composables/useAuthors'
import QmPagination from './QmPagination.vue'
import { useAuthors } from '../composables/useAuthors'
const { keyword, data, error, busy, reload, page, pages } = useAuthors()

const props = defineProps<{ entry: number | null }>()
const emit = defineEmits<{ open: [id: number | null]; book: [id: number]; work: [id: number]; changed: [] }>()
const editing = ref(false)
watch(() => props.entry, () => { editing.value = false })
const detail = useCatalogRequest(signal => props.entry ? getAuthor(props.entry, signal) : Promise.resolve(null), () => props.entry)
function refresh(id: number | null) {
  editing.value = false
  reload()
  emit('changed')
  if (id === props.entry) detail.reload()
  else emit('open', id)
}
</script>

<template>
  <AuthorDialog v-if="editing" :person="detail.data.value ?? undefined" @cancel="editing = false" @saved="refresh" />
  <template v-else-if="entry">
    <QmButton @click="emit('open', null)">← 作者列表</QmButton>
    <AuthorDetail v-if="detail.data.value" :person="detail.data.value" @edit="editing = true"
      @work="emit('work', $event)" @book="emit('book', $event)" @deleted="refresh(null)" />
    <p v-else-if="detail.error.value" role="alert">{{ detail.error.value }} <QmButton @click="detail.reload()">重试</QmButton></p>
    <p v-else role="status">正在加载作者…</p>
  </template>
  <template v-else>
    <div class="catalog-line">
      <input v-model="keyword" class="qm-input" aria-label="搜索作者" placeholder="姓名或别名" />
      <QmButton variant="primary" @click="editing = true">新建作者</QmButton>
    </div>
    <p v-if="error" role="alert">{{ error }} <QmButton @click="reload()">重试</QmButton></p>
    <p v-else-if="busy" role="status">正在加载…</p>
    <p v-else-if="!data?.total">未找到匹配结果</p>
    <button v-for="person in data?.items" :key="person.id" class="catalog-row" @click="emit('open', person.id)">
      <strong>{{ person.name }}</strong><span>{{ person.aliases }}　{{ person.lifespan }}　#{{ person.id }}</span>
    </button>
    <QmPagination v-if="pages > 1" v-model:page="page" :total="pages" />
  </template>
</template>
