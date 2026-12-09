<!-- 筛选浮层：锚定在触发器旁的 Popover，承载题库的三级筛选。
     Teleport 到 body 并用 fixed 定位——题库列表与作答区都是滚动容器，浮层留在原地会被裁掉。
     内部的 QmSelect 菜单与 QmTreeSelect 面板同样 Teleport 到 body，这里把它们算作浮层内部，
     点它们不会误关本层。 -->
<script setup lang="ts">
import { useAnchoredLayer } from '../composables/useAnchoredLayer'

withDefaults(defineProps<{ label?: string; activeCount?: number }>(), { label: '筛选', activeCount: 0 })

const { open, triggerRef, layerRef, layerStyle, toggle } = useAnchoredLayer({
  maxHeight: 320,
  // 三级筛选：三个 28px 触发器 + 间距 + 上下内边距
  contentHeight: () => 132,
  minHeight: 96,
  /** 高于弹窗遮罩（100），低于内部下拉菜单（105）与选节面板（108）。 */
  zIndex: 104,
  // 窄屏下铺满视口宽度，只留浮层与视口的边距
  width: () => (window.innerWidth <= 760 ? window.innerWidth - 16 : 300),
  isInside: (target) =>
    target instanceof Element && target.closest('.qm-select-menu, .qm-scrim, .qm-picker') !== null,
})
</script>

<template>
  <button
    ref="triggerRef"
    type="button"
    class="qm-select-trigger qm-filter-trigger"
    :class="{ open }"
    aria-haspopup="dialog"
    :aria-expanded="open"
    @click="toggle"
  >
    <svg class="qm-filter-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true">
      <path d="M2.5 4h11M4.5 8h7M6.5 12h3" />
    </svg>
    <span class="qm-select-value">{{ label }}</span>
    <span v-if="activeCount" class="qm-filter-count">{{ activeCount }}</span>
  </button>
  <Teleport to="body">
    <div v-if="open" ref="layerRef" class="qm-filter-pop" :style="layerStyle" role="dialog" :aria-label="label">
      <slot />
    </div>
  </Teleport>
</template>
