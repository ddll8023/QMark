<!-- 人物资料编辑，姓名允许重复。 -->
<script setup lang="ts">
import QmButton from "./QmButton.vue"
import { ref } from 'vue'
import { saveAuthor, type Person } from '../api/authors'
import { messageOf } from '../api/client'

const props = defineProps<{ person?: Person }>()
const emit = defineEmits<{ cancel: []; saved: [id: number] }>()
const draft = ref({ name: props.person?.name ?? '', aliases: props.person?.aliases ?? '',
  lifespan: props.person?.lifespan ?? '', bio: props.person?.bio ?? '', id: props.person?.id })
const busy = ref(false)
const error = ref('')
async function submit() {
  if (busy.value) return
  busy.value = true
  try {
    emit('saved', (await saveAuthor(draft.value)).id)
  } catch (reason) {
    error.value = messageOf(reason, '保存作者失败')
  } finally {
    busy.value = false
  }
}

defineExpose({ busy })
</script>

<template>
  <form class="catalog-form" @submit.prevent="submit">
    <h2>{{ person ? '编辑作者' : '新建作者' }}</h2>
    <label>姓名<input v-model.trim="draft.name" class="qm-input" maxlength="191" required /></label>
    <label>别名<input v-model="draft.aliases" class="qm-input" maxlength="512" /></label>
    <label>生卒信息<input v-model="draft.lifespan" class="qm-input" maxlength="128" /></label>
    <label>简介<textarea v-model="draft.bio" class="qm-input" rows="8" maxlength="4000" /></label>
    <p v-if="error" role="alert">{{ error }}</p>
    <div class="catalog-line">
      <QmButton :disabled="busy" @click="emit('cancel')">取消</QmButton>
      <QmButton type="submit" variant="primary" :loading="busy">保存作者</QmButton>
    </div>
  </form>
</template>
