<!-- 按人物编号选择署名，重名时展示生卒信息与编号。 -->
<script setup lang="ts">
import QmButton from "./QmButton.vue"
import { ref } from 'vue'
import type { BookAuthorInput, AuthorRole } from '../api/books'
import { roles, saveAuthor, type Person } from '../api/authors'
import { messageOf } from '../api/client'
import QmSelect from './QmSelect.vue'
import QmPagination from './QmPagination.vue'
import { useAuthors } from '../composables/useAuthors'
const { keyword, data, error, busy, reload, page, pages } = useAuthors()

const credits = defineModel<BookAuthorInput[]>({ required: true })
const options = (Object.keys(roles) as AuthorRole[]).map(value => ({ value, label: roles[value] }))
const creating = ref(false)
const failure = ref('')
const lifespan = ref('')

function choose(person: Person) {
  if (credits.value.some(x => x.id === person.id && x.role === 'author')) {
    failure.value = `${person.name} 已在署名中`
    return
  }
  credits.value = [...credits.value, { id: person.id, name: person.name, role: 'author' }]
  keyword.value = ''
  lifespan.value = ''
  failure.value = ''
}

async function create() {
  if (creating.value || !keyword.value.trim()) return
  creating.value = true
  try {
    choose(await saveAuthor({ name: keyword.value, lifespan: lifespan.value, aliases: '', bio: '' }))
  } catch (reason) {
    failure.value = messageOf(reason, '新建作者失败')
  } finally {
    creating.value = false
  }
}
</script>

<template>
  <div class="qm-field">
    <span class="qm-field-label">署名与角色</span>
    <div v-for="(person, i) in credits" :key="i" class="credit">
      <span>{{ person.name }} · #{{ person.id }}</span>
      <QmSelect :model-value="person.role" :options="options" aria-label="署名角色"
        @update:model-value="role => credits = credits.map((x, j) => i === j ? { ...x, role } : x)" />
      <QmButton variant="text" @click="credits = credits.filter((_, j) => i !== j)">移除</QmButton>
    </div>
    <input v-model="keyword" class="qm-input" aria-label="搜索作者" placeholder="输入姓名或别名添加署名" maxlength="191" :disabled="creating" @keydown.enter.prevent />
    <div v-if="keyword.trim()" class="choices">
    <p v-if="error" role="alert">{{ error }} <QmButton @click="reload()">重试</QmButton></p>
    <p v-else-if="busy" role="status">正在加载…</p>
    <p v-else-if="!data?.total">未找到匹配结果</p>
      <QmButton v-for="person in data?.items" :key="person.id" :disabled="creating" @click="choose(person)">
        {{ person.name }} {{ person.lifespan }} · #{{ person.id }}
      </QmButton>
    <QmPagination v-if="pages > 1" v-model:page="page" :total="pages" />
      <input v-model="lifespan" class="qm-input" aria-label="新作者生卒" placeholder="生卒信息（同名时用于区分）" maxlength="128" @keydown.enter.prevent />
      <QmButton :loading="creating" @click="create">新建独立作者「{{ keyword }}」并添加</QmButton>
      <p v-if="failure" role="alert">{{ failure }}</p>
    </div>
  </div>
</template>
<style scoped>
.credit { display:grid; grid-template-columns:minmax(0,1fr) 88px auto; align-items:center; gap:8px; overflow-wrap:anywhere }
.choices { display:flex; flex-wrap:wrap; gap:6px; max-height:220px; overflow:auto; padding:6px }
@media (max-width: 767px) {
  /* 候选与新建按钮允许换行，避免长姓名把弹窗正文撑出横向滚动 */
  .choices .qm-btn { white-space: normal; height: auto; min-height: 34px; padding: 6px 10px; line-height: 1.45; text-align: left; max-width: 100%; }
}
</style>
