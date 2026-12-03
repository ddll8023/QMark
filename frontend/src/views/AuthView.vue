<!-- 未登录入口：初始化为设置账号，已初始化为登录；两态共用一套表单与校验。 -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import QmButton from '../components/QmButton.vue'

const props = defineProps<{
  mode: 'setup' | 'login'
  submitting: boolean
  error: string
}>()

const emit = defineEmits<{ submit: [username: string, password: string] }>()

const username = ref('')
const password = ref('')
const confirm = ref('')
const localError = ref('')

const isSetup = computed(() => props.mode === 'setup')
const title = computed(() => (isSetup.value ? '设置账号' : '登录 QMark'))
const hint = computed(() =>
  isSetup.value ? '首次使用，先设置一个账号；密码至少 8 位。' : '输入账号与密码进入工作台。',
)
const shownError = computed(() => localError.value || props.error)

/** 本地先做完整性校验，避免把必然失败的请求发到服务端。 */
function submit(): void {
  localError.value = ''
  const name = username.value.trim()
  if (!name) {
    localError.value = '请输入用户名'
    return
  }
  if (isSetup.value && password.value.length < 8) {
    localError.value = '密码至少 8 位'
    return
  }
  if (!password.value) {
    localError.value = '请输入密码'
    return
  }
  if (isSetup.value && password.value !== confirm.value) {
    localError.value = '两次输入的密码不一致'
    return
  }
  emit('submit', name, password.value)
}
</script>

<template>
  <div class="qm-auth">
    <form class="qm-auth-card" @submit.prevent="submit">
      <h1 class="qm-auth-title">{{ title }}</h1>
      <p class="qm-auth-hint">{{ hint }}</p>

      <label class="qm-field">
        <span class="qm-field-label">用户名</span>
        <input
          v-model="username"
          class="qm-input"
          type="text"
          autocomplete="username"
          :disabled="submitting"
        />
      </label>

      <label class="qm-field">
        <span class="qm-field-label">密码</span>
        <input
          v-model="password"
          class="qm-input"
          type="password"
          :autocomplete="isSetup ? 'new-password' : 'current-password'"
          :disabled="submitting"
        />
      </label>

      <label v-if="isSetup" class="qm-field">
        <span class="qm-field-label">确认密码</span>
        <input
          v-model="confirm"
          class="qm-input"
          type="password"
          autocomplete="new-password"
          :disabled="submitting"
        />
      </label>

      <p v-if="shownError" class="qm-field-error">{{ shownError }}</p>

      <QmButton variant="primary" size="md" class="qm-auth-submit" type="submit" :loading="submitting">
        {{ isSetup ? '创建账号' : '登录' }}
      </QmButton>
    </form>
  </div>
</template>
