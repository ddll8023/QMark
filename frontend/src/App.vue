<!-- 根组件：按登录态装配工作台。知识库常驻，题库与书库按需挂载；同步 module、消费 question 深链，离开书库清理 scope、book、catalog、entry；再次点击书库导航回到书库首页。 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import SettingsDialog from './components/SettingsDialog.vue'
import ToastStack from './components/ToastStack.vue'
import TopBar from './components/TopBar.vue'
import TrashDrawer from './components/TrashDrawer.vue'
import { useAuth } from './composables/useAuth'
import { useModalFocusTrap } from './composables/useFocusTrap'
import AuthView from './views/AuthView.vue'
import BooksView from './views/BooksView.vue'
import LibraryView from './views/LibraryView.vue'
import QuestionBankView from './views/QuestionBankView.vue'

type ModuleKey = 'kb' | 'qb' | 'books'

/** 跨模块跳转的目标：题库点题 → 知识库定位原文。 */
interface KbTarget {
  documentId: number
  categoryId: number
  anchor: string
  token: number
}

const { state, username, submitting, error, bootstrap, submit, signOut } = useAuth()

// 全局模态焦点陷阱：所有 aria-modal 弹窗/抽屉共享 Tab 循环与关闭归还焦点
useModalFocusTrap()

/** 模板里只区分设置页与登录页，避免把 authed 一并传进 AuthView。 */
const authMode = computed<'setup' | 'login'>(() => (state.value === 'setup' ? 'setup' : 'login'))

onMounted(() => {
  consumeInitialUrl()
  window.addEventListener('popstate', syncFromUrl)
  void bootstrap()
})

onBeforeUnmount(() => {
  window.removeEventListener('popstate', syncFromUrl)
})

const active = ref<ModuleKey>('kb')
const trashOpen = ref(false)
const settingsOpen = ref(false)
/** 回收站变更后自增：知识库视图据此重拉分类与当前目录，不用卸载组件换取一致性。 */
const refreshToken = ref(0)
/** 品牌点击回到知识库列表：自增触发视图退回列表页，未保存改动仍经它自己的确认框。 */
const homeToken = ref(0)
/** 再次点击「书库」导航自增：书库视图据此退出阅读器与详情，回到模块概览首页。 */
const booksHomeToken = ref(0)
/** 深链打开题库时传给题库视图的定位请求；token 让同一道题重复请求也能重新定位。 */
const qbFocus = ref<{ id: number; token: number } | null>(null)
const kbTarget = ref<KbTarget | null>(null)

function moduleToQuery(key: ModuleKey): string {
  return key === 'qb' ? 'bank' : key
}

function queryToModule(raw: string | null): ModuleKey {
  if (raw === 'bank' || raw === 'qb') return 'qb'
  if (raw === 'books') return 'books'
  return 'kb'
}

function writeModuleUrl(key: ModuleKey, replace = false): void {
  const params = new URLSearchParams(window.location.search)
  params.set('module', moduleToQuery(key))
  if (key !== 'books') {
    for (const key of ['scope', 'book', 'catalog', 'entry']) params.delete(key)
  }
  params.delete('question')
  const query = params.toString()
  const nextUrl = `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`
  if (replace) window.history.replaceState({}, '', nextUrl)
  else window.history.pushState({}, '', nextUrl)
}

function switchModule(key: ModuleKey): void {
  if (active.value === key) {
    // 已在当前模块时再次点击「书库」：回到书库首页，不重建历史中的模块切换链
    if (key === 'books') booksHomeToken.value += 1
    return
  }
  active.value = key
  writeModuleUrl(key)
}

function syncFromUrl(): void {
  const params = new URLSearchParams(window.location.search)
  active.value = queryToModule(params.get('module'))
}

function goHome(): void {
  active.value = 'kb'
  homeToken.value += 1
  writeModuleUrl('kb')
}

/** 题库 → 知识库：带着文档与小标题锚点回去，由知识库视图负责切库、选文档与滚动。 */
function openDocument(target: { documentId: number; categoryId: number; anchor: string }): void {
  kbTarget.value = { ...target, token: Date.now() }
  switchModule('kb')
}

/**
 * 启动解析 URL 参数：恢复当前模块；若带一次性的 ?module=bank&question=<id> 深链，
 * 消费 question 后保留 module=bank，刷新时留在题库页。
 */
function consumeInitialUrl(): void {
  const params = new URLSearchParams(window.location.search)
  active.value = queryToModule(params.get('module'))
  if (active.value === 'qb') {
    const id = Number(params.get('question'))
    if (Number.isInteger(id) && id > 0) qbFocus.value = { id, token: Date.now() }
  }
  if (params.has('question')) {
    params.delete('question')
    const query = params.toString()
    window.history.replaceState({}, '', `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`)
  }
}

/** 初始化与登录共用入口，具体走哪条由 useAuth 按当前形态决定。 */
function handleAuthSubmit(name: string, password: string): void {
  void submit(name, password)
}

function handleSignOut(): void {
  void signOut()
}
</script>

<template>
  <div v-if="state === 'loading'" class="qm-auth-boot" aria-hidden="true"></div>

  <AuthView
    v-else-if="state === 'setup' || state === 'login'"
    :mode="authMode"
    :submitting="submitting"
    :error="error"
    @submit="handleAuthSubmit"
  />

  <div v-else class="qm-app">
    <TopBar
      :module="active"
      :username="username"
      @switch="switchModule"
      @home="goHome"
      @open-trash="trashOpen = true"
      @open-settings="settingsOpen = true"
      @sign-out="handleSignOut"
    />

    <div class="qm-body">
      <LibraryView
        v-show="active === 'kb'"
        :active="active === 'kb'"
        :refresh-token="refreshToken"
        :home-token="homeToken"
        :open-target="kbTarget"
      />
      <QuestionBankView
        v-if="active === 'qb'"
        :focus="qbFocus"
        @open-document="openDocument"
        @open-trash="trashOpen = true"
      />
      <BooksView v-if="active === 'books'" :home-token="booksHomeToken" />
    </div>

    <TrashDrawer :open="trashOpen" @close="trashOpen = false" @changed="refreshToken += 1" />
    <SettingsDialog
      :open="settingsOpen"
      :username="username"
      @close="settingsOpen = false"
      @sign-out="handleSignOut"
    />
    <ConfirmDialog />
    <ToastStack />
  </div>
</template>
