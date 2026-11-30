<!-- 中栏：Markdown 源码编辑与预览切换，预览标题注入锚点 id，并在滚动时上报当前章节。 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import 'markdown-it-texmath/css/texmath.css'
import type { Heading } from '../api/types'

const props = withDefaults(
  defineProps<{
    modelValue?: string
    headings?: Heading[]
    mode?: 'edit' | 'preview'
  }>(),
  { modelValue: '', headings: () => [], mode: 'edit' },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  navigate: [anchor: string]
  'visible-anchor': [anchor: string]
}>()

const markdown = new MarkdownIt({ html: false, linkify: true })
markdown.use(texmath, {
  engine: katex,
  delimiters: 'dollars',
  katexOptions: { trust: false, throwOnError: false },
})

const canvasRef = ref<HTMLDivElement | null>(null)
const previewRef = ref<HTMLElement | null>(null)
const html = ref('')
let scrollFrame = 0
let lastAnchor: string | null = null

function render(): void {
  // 锚点标记是持久化元数据，渲染前移除，避免作为注释文本出现在预览正文。
  const source = (props.modelValue || '').replace(/^<!--\s*qmark-anchor:[^>]*-->\s*$\n?/gm, '')
  html.value = markdown.render(source)
  nextTick(() => {
    const root = previewRef.value
    if (!root) return
    const titles = root.querySelectorAll('h1, h2, h3, h4, h5, h6')
    props.headings.forEach((heading, index) => {
      const element = titles[index] as HTMLElement | undefined
      if (element) element.id = heading.anchor
    })
  })
}

watch(() => [props.modelValue, props.headings, props.mode], render, { immediate: true, deep: true })

function onInput(event: Event): void {
  const target = event.target as HTMLTextAreaElement | null
  emit('update:modelValue', target?.value ?? '')
}

function onPreviewClick(event: MouseEvent): void {
  const target = (event.target as HTMLElement | null)?.closest('a[href]')
  if (!target) return
  const href = target.getAttribute('href') || ''
  if (!href.startsWith('#')) return
  event.preventDefault()
  emit('navigate', decodeURIComponent(href.slice(1)))
}

/** 取最后一个顶端越过参考线的标题作为当前章节；rAF 合并连续滚动事件。 */
function measureVisibleAnchor(): void {
  const root = canvasRef.value
  if (!root) return
  // 一级标题不参与章节高亮：它与中栏标题同义，没有独立章节语义。
  const titles = [...root.querySelectorAll<HTMLElement>('h2, h3, h4, h5, h6')].filter((element) => element.id)
  if (!titles.length) return
  const line = root.getBoundingClientRect().top + 24
  let current: string | null = null
  titles.forEach((element) => {
    if (element.getBoundingClientRect().top <= line) current = element.id
  })
  const anchor = current || titles[0].id
  if (anchor === lastAnchor) return
  lastAnchor = anchor
  emit('visible-anchor', anchor)
}

function onScroll(): void {
  if (scrollFrame) return
  scrollFrame = requestAnimationFrame(() => {
    scrollFrame = 0
    measureVisibleAnchor()
  })
}

watch(
  () => props.mode,
  (mode) => {
    // 编辑态没有可测量的标题位置，保持上一次高亮即可。
    if (mode === 'preview') {
      lastAnchor = null
      nextTick(measureVisibleAnchor)
    }
  },
)

onBeforeUnmount(() => {
  if (scrollFrame) cancelAnimationFrame(scrollFrame)
})
</script>

<template>
  <div ref="canvasRef" class="qm-canvas" @scroll.passive="onScroll">
    <textarea
      v-if="props.mode === 'edit'"
      class="qm-editor"
      :value="props.modelValue"
      aria-label="Markdown 源码编辑区"
      placeholder="从这里开始写…支持 Markdown 与 $...$ 公式"
      spellcheck="false"
      @input="onInput"
    ></textarea>
    <article v-else ref="previewRef" class="qm-preview" aria-label="文档预览" @click="onPreviewClick" v-html="html"></article>
  </div>
</template>
