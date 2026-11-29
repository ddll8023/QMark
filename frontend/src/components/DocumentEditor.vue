<!-- 中栏：Markdown 源码编辑与预览切换，预览标题注入锚点 id 供章节定位。 -->
<script setup>
import { nextTick, ref, watch } from 'vue'
import MarkdownIt from 'markdown-it'
import texmath from 'markdown-it-texmath'
import katex from 'katex'
import 'markdown-it-texmath/css/texmath.css'

const props = defineProps({
  modelValue: { type: String, default: '' },
  headings: { type: Array, default: () => [] },
  mode: { type: String, default: 'edit' },
})
const emit = defineEmits(['update:modelValue', 'navigate'])

const markdown = new MarkdownIt({ html: false, linkify: true })
markdown.use(texmath, {
  engine: katex,
  delimiters: 'dollars',
  katexOptions: { trust: false, throwOnError: false },
})

const previewRef = ref(null)
const html = ref('')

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
</script>

<template>
  <div class="qm-canvas">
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
