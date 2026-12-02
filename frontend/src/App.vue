<!-- 应用根组件：顶部栏切换「知识库 / 题库」；知识库视图常驻不卸载，切换模块不丢草稿；两个模块间支持双向跳转；回收站以抽屉挂在顶层。 -->
<script setup lang="ts">
import { ref } from 'vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import ToastStack from './components/ToastStack.vue'
import TopBar from './components/TopBar.vue'
import TrashDrawer from './components/TrashDrawer.vue'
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

const active = ref<ModuleKey>('kb')
const trashOpen = ref(false)
/** 回收站变更后自增：知识库视图据此重拉分类与当前目录，不用卸载组件换取一致性。 */
const refreshToken = ref(0)
/** 品牌点击回到知识库列表：自增触发视图退回列表页，未保存改动仍经它自己的确认框。 */
const homeToken = ref(0)
/** 阅读侧点题后传给题库视图的定位请求；token 让同一道题重复点击也能重新定位。 */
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

/** 知识库 → 题库：切到题库并定位该题。 */
function openQuestion(id: number): void {
  qbFocus.value = { id, token: Date.now() }
  active.value = 'qb'
}
</script>

<template>
  <div class="qm-app">
    <TopBar
      :module="active"
      @switch="active = $event"
      @home="goHome"
      @open-trash="trashOpen = true"
    />

    <div class="qm-body">
      <LibraryView
        v-show="active === 'kb'"
        :active="active === 'kb'"
        :refresh-token="refreshToken"
        :home-token="homeToken"
        :open-target="kbTarget"
        @open-question="openQuestion"
      />
      <QuestionBankView
        v-if="active === 'qb'"
        :focus="qbFocus"
        @open-document="openDocument"
      />
    </div>

    <TrashDrawer :open="trashOpen" @close="trashOpen = false" @changed="refreshToken += 1" />
    <ConfirmDialog />
    <ToastStack />
  </div>
</template>
