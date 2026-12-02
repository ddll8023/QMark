<!-- 应用根组件：顶部栏切换「知识库 / 题库」；知识库视图常驻不卸载，切换模块不丢草稿；回收站以抽屉挂在顶层。 -->
<script setup lang="ts">
import { ref } from 'vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import ToastStack from './components/ToastStack.vue'
import TopBar from './components/TopBar.vue'
import TrashDrawer from './components/TrashDrawer.vue'
import LibraryView from './views/LibraryView.vue'
import QuestionBankView from './views/QuestionBankView.vue'

type ModuleKey = 'kb' | 'qb'

const active = ref<ModuleKey>('kb')
const trashOpen = ref(false)
/** 回收站变更后自增：知识库视图据此重拉分类与当前目录，不用卸载组件换取一致性。 */
const refreshToken = ref(0)
/** 品牌点击回到知识库列表：自增触发视图退回列表页，未保存改动仍经它自己的确认框。 */
const homeToken = ref(0)

function goHome(): void {
  active.value = 'kb'
  homeToken.value += 1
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
      />
      <QuestionBankView v-if="active === 'qb'" />
    </div>

    <TrashDrawer :open="trashOpen" @close="trashOpen = false" @changed="refreshToken += 1" />
    <ConfirmDialog />
    <ToastStack />
  </div>
</template>
