<!-- 应用根组件：先按登录态决定渲染登录页还是工作台；顶部栏切换「知识库 / 题库」，知识库视图常驻不卸载；回收站以抽屉、设置以弹窗挂在顶层；启动时消费 `?module=bank&question=` 深链并清理参数。 -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import SettingsDialog from './components/SettingsDialog.vue'
import ToastStack from './components/ToastStack.vue'
import TopBar from './components/TopBar.vue'
import TrashDrawer from './components/TrashDrawer.vue'
import { useAuth } from './composables/useAuth'
import AuthView from './views/AuthView.vue'
import LibraryView from './views/LibraryView.vue'
import QuestionBankView from './views/QuestionBankView.vue'

type ModuleKey = 'kb' | 'qb'

/** 跨模块跳转的目标：题库点题 → 知识库定位原文。 */
interface KbTarget {
  documentId: number
  categoryId: number
  anchor: string
  token: number
}

const { state, username, submitting, error, bootstrap, submit, signOut } = useAuth()

/** 模板里只区分设置页与登录页，避免把 authed 一并传进 AuthView。 */
const authMode = computed<'setup' | 'login'>(() => (state.value === 'setup' ? 'setup' : 'login'))

onMounted(() => {
  consumeDeepLink()
  void bootstrap()
})

const active = ref<ModuleKey>('kb')
const trashOpen = ref(false)
const settingsOpen = ref(false)
/** 回收站变更后自增：知识库视图据此重拉分类与当前目录，不用卸载组件换取一致性。 */
const refreshToken = ref(0)
/** 品牌点击回到知识库列表：自增触发视图退回列表页，未保存改动仍经它自己的确认框。 */
const homeToken = ref(0)
/** 深链打开题库时传给题库视图的定位请求；token 让同一道题重复请求也能重新定位。 */
const qbFocus = ref<{ id: number; token: number } | null>(null)
const kbTarget = ref<KbTarget | null>(null)

function goHome(): void {
  active.value = 'kb'
  homeToken.value += 1
}

/** 题库 → 知识库：带着文档与小标题锚点回去，由知识库视图负责切库、选文档与滚动。 */
function openDocument(target: { documentId: number; categoryId: number; anchor: string }): void {
  kbTarget.value = { ...target, token: Date.now() }
  active.value = 'kb'
}

/**
 * 深链入口：?module=bank&question=<id> 用于从阅读页另开标签页直达题库某题。
 * 读取后立刻清掉参数，否则刷新或再次切换模块会被这条一次性请求反复拉走。
 */
function consumeDeepLink(): void {
  const params = new URLSearchParams(window.location.search)
  if (params.get('module') !== 'bank') return
  active.value = 'qb'
  const id = Number(params.get('question'))
  if (Number.isInteger(id) && id > 0) qbFocus.value = { id, token: Date.now() }
  params.delete('module')
  params.delete('question')
  const query = params.toString()
  window.history.replaceState({}, '', `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`)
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
      @switch="active = $event"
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
