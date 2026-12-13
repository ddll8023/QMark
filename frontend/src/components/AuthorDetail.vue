<!-- 人物抽屉内详情：资料、署名作品、署名书籍与收录选集分开展示。 -->
<script setup lang="ts">
import { ref } from 'vue'
import { deleteAuthor, roles, type PersonDetail } from '../api/authors'
import { messageOf } from '../api/client'
import { requestConfirm } from '../composables/useConfirm'
import QmButton from './QmButton.vue'

const props = defineProps<{ person: PersonDetail }>()
const emit = defineEmits<{ deleted: []; book: [id: number]; work: [id: number] }>()
const error = ref('')
const deleting = ref(false)

async function remove() {
  if (
    deleting.value ||
    !(await requestConfirm({
      title: '删除作者',
      danger: true,
      description: `永久删除「${props.person.name}」的人物资料？此操作不可撤销。`,
      confirmLabel: '删除作者',
    }))
  ) {
    return
  }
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
  <article class="qm-author-detail">
    <header class="qm-author-head">
      <div class="qm-author-head-info">
        <h2 class="qm-author-name">{{ person.name }}</h2>
        <div class="qm-author-meta">
          <span class="qm-num">#{{ person.id }}</span>
          <span v-if="person.lifespan">{{ person.lifespan }}</span>
          <span v-if="person.aliases">别名：{{ person.aliases }}</span>
        </div>
      </div>
      <QmButton
        v-if="!person.works.length && !person.books.length"
        variant="danger"
        size="sm"
        :loading="deleting"
        @click="remove"
      >删除作者</QmButton>
    </header>

    <p v-if="error" class="qm-author-err" role="alert">{{ error }}</p>
    <p v-if="person.bio" class="qm-author-bio">{{ person.bio }}</p>

    <section class="qm-author-sec">
      <h3 class="qm-author-sec-title">署名作品（{{ person.works.length }}）</h3>
      <div v-if="person.works.length" class="qm-rel-list">
        <button
          v-for="w in person.works"
          :key="`${w.id}-${w.role}`"
          type="button"
          class="qm-rel-row"
          @click="emit('work', w.id)"
        >
          <span class="qm-rel-title">{{ w.title }}</span>
          <span class="qm-rel-meta">{{ w.kind ? `${w.kind} · ` : '' }}{{ roles[w.role] }}</span>
        </button>
      </div>
      <p v-else class="qm-muted-3">暂无署名作品</p>
    </section>

    <section v-if="person.books.length" class="qm-author-sec">
      <h3 class="qm-author-sec-title">署名书籍（{{ person.books.length }}）</h3>
      <div class="qm-rel-list">
        <button
          v-for="b in person.books"
          :key="`${b.id}-${b.role}`"
          type="button"
          class="qm-rel-row"
          @click="emit('book', b.id)"
        >
          <span class="qm-rel-title">{{ b.title }}</span>
          <span class="qm-rel-meta">{{ roles[b.role] }}</span>
        </button>
      </div>
    </section>

    <section v-if="person.sources.length" class="qm-author-sec">
      <h3 class="qm-author-sec-title">收录选集（{{ person.sources.length }}）</h3>
      <div class="qm-rel-list">
        <button
          v-for="b in person.sources"
          :key="b.id"
          type="button"
          class="qm-rel-row"
          @click="emit('book', b.id)"
        >
          <span class="qm-rel-title">{{ b.title }}</span>
          <span class="qm-rel-meta">查看书目 →</span>
        </button>
      </div>
    </section>
  </article>
</template>

<style scoped>
.qm-author-detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.qm-author-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--line);
}
.qm-author-head-info {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.qm-author-name {
  margin: 0;
  font-size: 18px;
  font-weight: 650;
  color: var(--text);
}
.qm-author-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  font-size: 12.5px;
  color: var(--text-2);
}
.qm-num {
  font-variant-numeric: tabular-nums;
}
.qm-author-err {
  margin: 0;
  font-size: 12.5px;
  color: var(--danger);
}
.qm-author-bio {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--text-2);
  white-space: pre-wrap;
}
.qm-author-sec {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.qm-author-sec-title {
  margin: 0;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--text-3);
}
.qm-rel-list {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow: hidden;
  background: var(--surface);
}
.qm-rel-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 9px 12px;
  border: 0;
  border-bottom: 1px solid var(--line);
  background: transparent;
  color: var(--text);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  transition: background var(--dur) var(--ease);
}
.qm-rel-row:last-child { border-bottom: 0; }
.qm-rel-row:hover { background: var(--surface-2); }
.qm-rel-title { font-weight: 500; }
.qm-rel-meta { font-size: 11.5px; color: var(--text-3); flex-shrink: 0; }
.qm-muted-3 { margin: 0; font-size: 12px; color: var(--text-3); }
</style>
