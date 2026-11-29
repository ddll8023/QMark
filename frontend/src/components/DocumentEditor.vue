<!-- 中栏：Markdown 源码编辑与预览切换，预览标题注入锚点 id，并在滚动时上报当前章节。 -->
<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import 'markdown-it-texmath/css/texmath.css'

const props = defineProps({
  modelValue: { type: String, default: '' },
  headings: { type: Array, default: () => [] },
  mode: { type: String, default: 'edit' },
})
const emit = defineEmits(['update:modelValue', 'navigate', 'visible-anchor'])

const markdown = new MarkdownIt({ html: false, linkify: true })
markdown.use(texmath, {
  engine: katex,
  delimiters: 'dollars',
  katexOptions: { trust: false, throwOnError: false },
})

const canvasRef = ref(null)
const previewRef = ref(null)
const html = ref('')
let scrollFrame = 0
let lastAnchor = null

function render() {
  // 锚点标记是持久化元数据，渲染前移除，避免作为注释文本出现在预览正文。
  const source = (props.modelValue || '').replace(/^<!--\s*qmark-anchor:[^>]*-->\s*$\n?/gm, '')
  html.value = markdown.render(source)
  nextTick(() => {
    const root = previewRef.value
    if (!root) return
    const titles = root.querySelectorAll('h1, h2, h3, h4, h5, h6')
    props.headings.forEach((heading, index) => {
      if (titles[index]) titles[index].id = heading.anchor
    })
  })
}

watch(() => [props.modelValue, props.headings, props.mode], render, { immediate: true, deep: true })

function onInput(event) {
  emit('update:modelValue', event.target.value)
}

function onPreviewClick(event) {
  const target = event.target.closest('a[href]')
  if (!target) return
  const href = target.getAttribute('href') || ''
  if (!href.startsWith('#')) return
  event.preventDefault()
  emit('navigate', decodeURIComponent(href.slice(1)))
}

/** 取最后一个顶端越过参考线的标题作为当前章节；rAF 合并连续滚动事件。 */
function measureVisibleAnchor() {
  const root = canvasRef.value
  if (!root) return
  // 一级标题在预览中被隐藏（与中栏标题重复），display:none 的 rect 恒为 0，必须排除。
  const titles = [...root.querySelectorAll('h2, h3, h4, h5, h6')].filter((element) => element.id)
  if (!titles.length) return
  const line = root.getBoundingClientRect().top + 24
  let current = null
  titles.forEach((element) => {
    if (element.getBoundingClientRect().top <= line) current = element.id
  })
  const anchor = current || titles[0].id
  if (anchor === lastAnchor) return
  lastAnchor = anchor
  emit('visible-anchor', anchor)
}

function onScroll() {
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
      spellcheck="false"
      @input="onInput"
    ></textarea>
    <article v-else ref="previewRef" class="qm-preview" aria-label="文档预览" @click="onPreviewClick" v-html="html"></article>
  </div>
</template>
