<!-- 设置弹窗：主题、阅读字号、默认打开方式、导入同名策略与账号信息，改动即时生效并保存在本机浏览器。 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import QmButton from './QmButton.vue'
import {
  READING_SIZE_PX,
  setDefaultMode,
  setReadingSize,
  setSkipExisting,
  setTheme,
  useSettings,
} from '../composables/useSettings'
import type { OpenMode, ReadingSize, ThemeMode } from '../composables/useSettings'

const props = defineProps<{ open: boolean; username: string }>()

const emit = defineEmits<{ close: []; 'sign-out': [] }>()

const { settings } = useSettings()
const closeRef = ref<InstanceType<typeof QmButton> | null>(null)

const THEME_OPTIONS: { value: ThemeMode; label: string }[] = [
  { value: 'light', label: '浅色' },
  { value: 'dark', label: '深色' },
  { value: 'system', label: '跟随系统' },
]
const SIZE_OPTIONS: { value: ReadingSize; label: string }[] = [
  { value: 'small', label: '小' },
  { value: 'standard', label: '标准' },
  { value: 'large', label: '大' },
  { value: 'xlarge', label: '特大' },
]
const MODE_OPTIONS: { value: OpenMode; label: string }[] = [
  { value: 'preview', label: '预览' },
  { value: 'edit', label: '编辑' },
]

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') emit('close')
}

watch(
  () => props.open,
  async (isOpen) => {
    if (isOpen) {
      await nextTick()
      closeRef.value?.focus()
      document.addEventListener('keydown', onKeydown)
    } else {
      document.removeEventListener('keydown', onKeydown)
    }
  },
)

/** 先关弹窗再退出：登录后根组件仍挂载，未关闭的弹窗会在重新登录后残留。 */
function signOut(): void {
  emit('close')
  emit('sign-out')
}

onBeforeUnmount(() => document.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div v-if="props.open" class="qm-scrim" @click.self="emit('close')">
      <div class="qm-settings" role="dialog" aria-modal="true" aria-labelledby="qm-settings-title">
        <div class="qm-settings-head">
          <h2 id="qm-settings-title">设置</h2>
          <QmButton ref="closeRef" icon-only aria-label="关闭" @click="emit('close')">
            <svg class="qm-btn-icon-svg" viewBox="0 0 16 16" aria-hidden="true">
              <path d="M4 4l8 8M12 4l-8 8" />
            </svg>
          </QmButton>
        </div>

        <div class="qm-settings-body">
          <section class="qm-settings-group">
            <h3>外观</h3>
            <div class="qm-settings-row">
              <div class="qm-settings-label">
                <strong>主题</strong>
                <span>选择浅色或深色，也可跟随系统外观自动切换</span>
              </div>
              <div class="qm-seg" role="radiogroup" aria-label="主题">
                <button
                  v-for="option in THEME_OPTIONS"
                  :key="option.value"
                  type="button"
                  role="radio"
                  class="qm-seg-item"
                  :class="{ active: settings.theme === option.value }"
                  :aria-checked="settings.theme === option.value"
                  @click="setTheme(option.value)"
                >{{ option.label }}</button>
              </div>
            </div>
            <div class="qm-settings-row">
              <div class="qm-settings-label">
                <strong>阅读字号</strong>
                <span>调整正文与题目阅读区的显示大小，界面控件不随之缩放</span>
              </div>
              <div class="qm-seg" role="radiogroup" aria-label="阅读字号">
                <button
                  v-for="option in SIZE_OPTIONS"
                  :key="option.value"
                  type="button"
                  role="radio"
                  class="qm-seg-item"
                  :class="{ active: settings.readingSize === option.value }"
                  :aria-checked="settings.readingSize === option.value"
                  @click="setReadingSize(option.value)"
                >{{ option.label }}</button>
              </div>
            </div>
            <div class="qm-settings-preview" aria-hidden="true">
              <p class="qm-settings-preview-line" :style="{ fontSize: READING_SIZE_PX[settings.readingSize] }">
                把零散笔记整理成结构化的文档，再为关键章节配上题目，阅读与检验就能连成一条线。
              </p>
              <p class="qm-settings-preview-meta">示例 · {{ READING_SIZE_PX[settings.readingSize] }}</p>
            </div>
          </section>

          <section class="qm-settings-group">
            <h3>阅读与编辑</h3>
            <div class="qm-settings-row">
              <div class="qm-settings-label">
                <strong>默认打开方式</strong>
                <span>打开文档时先进入阅读预览，还是直接编辑源码</span>
              </div>
              <div class="qm-seg" role="radiogroup" aria-label="默认打开方式">
                <button
                  v-for="option in MODE_OPTIONS"
                  :key="option.value"
                  type="button"
                  role="radio"
                  class="qm-seg-item"
                  :class="{ active: settings.defaultMode === option.value }"
                  :aria-checked="settings.defaultMode === option.value"
                  @click="setDefaultMode(option.value)"
                >{{ option.label }}</button>
              </div>
            </div>
          </section>

          <section class="qm-settings-group">
            <h3>导入</h3>
            <div class="qm-settings-row">
              <div class="qm-settings-label">
                <strong>跳过同名文件</strong>
                <span>当前知识库已有同名文档时，不重复导入</span>
              </div>
              <button
                type="button"
                class="qm-switch"
                role="switch"
                aria-label="跳过同名文件"
                :aria-checked="settings.skipExisting"
                @click="setSkipExisting(!settings.skipExisting)"
              ></button>
            </div>
          </section>

          <section class="qm-settings-group">
            <h3>账号</h3>
            <div class="qm-settings-row">
              <div class="qm-settings-label">
                <strong>{{ props.username }}</strong>
                <span>单账号 · 已登录</span>
              </div>
              <QmButton @click="signOut">退出登录</QmButton>
            </div>
            <div class="qm-settings-row">
              <div class="qm-settings-label">
                <strong>修改密码</strong>
                <span>需要新增服务端接口，后续版本提供</span>
              </div>
              <QmButton disabled>即将上线</QmButton>
            </div>
          </section>
        </div>

        <div class="qm-settings-foot">更改即时生效，保存在本机浏览器</div>
      </div>
    </div>
  </Teleport>
</template>
