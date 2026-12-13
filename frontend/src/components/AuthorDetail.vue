<!-- 人物资料、创作与收录来源分开展示。 -->
<script setup lang="ts">
import QmButton from "./QmButton.vue"
import { ref } from 'vue'
import { roles, deleteAuthor, type PersonDetail } from '../api/authors'
import { messageOf } from '../api/client'
import { requestConfirm } from '../composables/useConfirm'

const props = defineProps<{ person: PersonDetail }>()
const emit = defineEmits<{ edit: []; deleted: []; book: [id: number]; work: [id: number] }>()
const error = ref('')
const deleting = ref(false)
async function remove() {
  if (deleting.value || !await requestConfirm({ title: '删除作者', danger: true,
    description: '永久删除「' + props.person.name + '」的人物资料？此操作不可撤销。', confirmLabel: '删除作者' })) return
  deleting.value = true
  try {
    await deleteAuthor(props.person.id)
    emit('deleted')
  } catch (reason) {
    error.value = messageOf(reason, '删除作者失败')
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <article class="catalog-form">
    <div class="catalog-line">
      <h2>{{ person.name }}</h2><span>#{{ person.id }}　{{ person.lifespan }}</span>
      <QmButton @click="emit('edit')">编辑</QmButton>
      <QmButton v-if="!person.works.length && !person.books.length" variant="danger" :loading="deleting" @click="remove">删除作者</QmButton>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="person.aliases">别名：{{ person.aliases }}</p>
    <p style="white-space:pre-wrap">{{ person.bio }}</p>
    <h3>作品</h3>
    <button v-for="w in person.works" :key="w.id + w.role" class="catalog-row" @click="emit('work', w.id)">
      {{ w.title }}<span>{{ w.kind }} · {{ roles[w.role] }}</span>
    </button>
    <p v-if="!person.works.length">暂无作品</p>
    <h3 v-if="person.books.length">署名书籍</h3>
    <button v-for="b in person.books" :key="b.id + b.role" class="catalog-row" @click="emit('book', b.id)">
      {{ b.title }}<span>{{ roles[b.role] }}</span>
    </button>
    <h3 v-if="person.sources.length">收录选集</h3>
    <button v-for="b in person.sources" :key="b.id" class="catalog-row" @click="emit('book', b.id)">{{ b.title }}</button>
  </article>
</template>
