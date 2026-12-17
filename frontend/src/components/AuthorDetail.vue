<!-- 人物抽屉内详情：资料、署名作品、署名书籍与收录选集分开展示。 -->
<script setup lang="ts">
import { ref } from 'vue'
import { deleteAuthor, roles, type PersonDetail } from '../api/authors'
import { messageOf } from '../api/client'
import { requestConfirm } from '../composables/useConfirm'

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

defineExpose({ remove, deleting })
</script>

<template>
  <article class="qm-author-detail">
    <header class="qm-author-hero">
      <span class="qm-author-hero-avatar" aria-hidden="true">{{ person.name.slice(0, 1) }}</span>
      <div class="qm-author-hero-info">
        <div class="qm-author-hero-name-row">
          <h2 class="qm-author-hero-name">{{ person.name }}</h2>
          <span class="qm-author-hero-id">#{{ person.id }}</span>
        </div>
        <div v-if="person.aliases || person.lifespan" class="qm-author-hero-sub">
          <span v-if="person.aliases">{{ person.aliases }}</span>
          <span v-if="person.aliases && person.lifespan"> · </span>
          <span v-if="person.lifespan">{{ person.lifespan }}</span>
        </div>
      </div>
    </header>

    <div class="qm-author-stats">
      <div class="qm-stat-box">
        <span class="qm-stat-label">署名书籍</span>
        <span class="qm-stat-num" :class="{ 'is-zero': !person.books.length }">{{ person.books.length }}</span>
      </div>
      <div class="qm-stat-box">
        <span class="qm-stat-label">署名作品</span>
        <span class="qm-stat-num" :class="{ 'is-zero': !person.works.length }">{{ person.works.length }}</span>
      </div>
    </div>

    <p v-if="error" class="qm-author-err" role="alert">{{ error }}</p>
    <p v-if="person.bio" class="qm-author-bio">{{ person.bio }}</p>

    <section class="qm-d-section">
      <div class="qm-d-sec-head">
        <h3 class="qm-d-sec-title">署名书籍</h3>
        <span class="qm-d-sec-count">{{ person.books.length }} 部</span>
      </div>
      <div v-if="person.books.length" class="qm-d-list">
        <button
          v-for="b in person.books"
          :key="`${b.id}-${b.role}`"
          type="button"
          class="qm-d-row"
          @click="emit('book', b.id)"
        >
          <span class="qm-d-row-left">
            <span class="qm-mini-cover" aria-hidden="true">{{ b.title.slice(0, 1) }}</span>
            <span class="qm-d-row-title">{{ b.title }}</span>
          </span>
          <span class="qm-d-row-right">
            <span class="qm-pill is-accent">{{ roles[b.role] }}</span>
            <span class="qm-d-chev" aria-hidden="true">›</span>
          </span>
        </button>
      </div>
      <p v-else class="qm-muted-3">暂无署名书籍</p>
    </section>

    <section class="qm-d-section">
      <div class="qm-d-sec-head">
        <h3 class="qm-d-sec-title">署名作品</h3>
        <span class="qm-d-sec-count">{{ person.works.length }} 篇</span>
      </div>
      <div v-if="person.works.length" class="qm-d-list">
        <button
          v-for="w in person.works"
          :key="`${w.id}-${w.role}`"
          type="button"
          class="qm-d-row"
          @click="emit('work', w.id)"
        >
          <span class="qm-d-row-left">
            <span class="qm-d-doc-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <polyline points="14 2 14 8 20 8" />
                <line x1="8" y1="13" x2="16" y2="13" />
                <line x1="8" y1="17" x2="13" y2="17" />
              </svg>
            </span>
            <span class="qm-d-row-title">{{ w.title }}</span>
          </span>
          <span class="qm-d-row-right">
            <span v-if="w.kind" class="qm-pill">{{ w.kind }}</span>
            <span class="qm-pill is-accent">{{ roles[w.role] }}</span>
            <span class="qm-d-chev" aria-hidden="true">›</span>
          </span>
        </button>
      </div>
      <p v-else class="qm-muted-3">暂无署名作品</p>
    </section>

    <section v-if="person.sources.length" class="qm-d-section">
      <div class="qm-d-sec-head">
        <h3 class="qm-d-sec-title">收录选集</h3>
        <span class="qm-d-sec-count">{{ person.sources.length }} 部</span>
      </div>
      <div class="qm-d-list">
        <button
          v-for="b in person.sources"
          :key="b.id"
          type="button"
          class="qm-d-row"
          @click="emit('book', b.id)"
        >
          <span class="qm-d-row-left">
            <span class="qm-mini-cover" aria-hidden="true">{{ b.title.slice(0, 1) }}</span>
            <span class="qm-d-row-title">{{ b.title }}</span>
          </span>
          <span class="qm-d-row-right">
            <span class="qm-d-chev" aria-hidden="true">›</span>
          </span>
        </button>
      </div>
    </section>
  </article>
</template>

<style scoped>
.qm-author-detail {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.qm-author-hero {
  display: flex;
  align-items: center;
  gap: 16px;
}
.qm-author-hero-avatar {
  width: 58px;
  height: 58px;
  border-radius: 15px;
  flex: none;
  background: linear-gradient(155deg, #f5f5f8 0%, #e9e9ef 100%);
  border: 1px solid var(--line);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: "Songti SC", "Noto Serif SC", "STSong", Georgia, serif;
  font-size: 25px;
  font-weight: 600;
  color: var(--text);
}
:global(html[data-theme="dark"]) .qm-author-hero-avatar {
  background: linear-gradient(155deg, #2d2d32 0%, #232327 100%);
}
.qm-author-hero-info { min-width: 0; }
.qm-author-hero-name-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.qm-author-hero-name {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text);
}
.qm-author-hero-id {
  font-family: var(--mono);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  background: var(--surface-2);
}
.qm-author-hero-sub {
  font-size: 12.5px;
  color: var(--text-2);
  margin-top: 4px;
}

.qm-author-stats {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.qm-stat-box {
  padding: 12px 14px;
  border-radius: var(--radius-md);
  background: var(--surface-2);
  border: 1px solid var(--line);
  display: flex;
  align-items: baseline;
  justify-content: space-between;
}
.qm-stat-label { font-size: 12px; color: var(--text-2); }
.qm-stat-num {
  font-size: 18px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--text);
}
.qm-stat-num.is-zero { color: var(--text-3); font-weight: 600; }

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

.qm-d-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.qm-d-sec-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.qm-d-sec-title {
  margin: 0;
  font-size: 13.5px;
  font-weight: 650;
  color: var(--text);
}
.qm-d-sec-count {
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--text-3);
}

.qm-d-list {
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface);
  overflow: hidden;
}
.qm-d-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 11px 14px;
  border: 0;
  border-bottom: 1px solid var(--line);
  background: transparent;
  color: var(--text);
  text-align: left;
  cursor: pointer;
  transition: background var(--dur) var(--ease);
}
.qm-d-row:last-child { border-bottom: 0; }
.qm-d-row:hover { background: var(--surface-2); }

.qm-d-row-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.qm-d-row-title {
  font-size: 13.5px;
  font-weight: 550;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.qm-d-row-right {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.qm-mini-cover {
  width: 24px;
  height: 32px;
  border-radius: 3px 4px 4px 3px;
  background: linear-gradient(155deg, #f7f7f9 0%, #e9e9ef 100%);
  border: 1px solid var(--line);
  box-shadow: inset 2.5px 0 0 rgba(0, 0, 0, 0.08);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: "Songti SC", "Noto Serif SC", "STSong", Georgia, serif;
  font-size: 11px;
  font-weight: 600;
  flex-shrink: 0;
}
:global(html[data-theme="dark"]) .qm-mini-cover {
  background: linear-gradient(155deg, #2d2d32 0%, #222226 100%);
  box-shadow: inset 2.5px 0 0 rgba(0, 0, 0, 0.36);
}
.qm-d-doc-icon {
  display: inline-flex;
  color: var(--text-3);
  flex-shrink: 0;
}

.qm-pill {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 6px;
  background: var(--surface-2);
  color: var(--text-2);
  font-size: 11.5px;
  font-weight: 500;
}
.qm-pill.is-accent {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 550;
}
.qm-d-chev {
  color: var(--text-3);
  font-size: 15px;
  line-height: 1;
}
.qm-muted-3 { margin: 0; font-size: 12px; color: var(--text-3); }
</style>
