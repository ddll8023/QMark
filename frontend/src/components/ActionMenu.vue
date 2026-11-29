<!-- 行内菜单：锚定触发元素定位，点击外部或按 Esc 收起，不遮挡主画布操作。 -->
<script setup>
import { nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  anchor: { type: Object, default: null },
  items: { type: Array, default: () => [] },
})
const emit = defineEmits(['select', 'close'])

const menuRef = ref(null)
const position = reactive({ top: '0px', left: '0px' })

async function place() {
  await nextTick()
  const el = menuRef.value
  const anchorEl = props.anchor
  if (!el || !anchorEl) return
  const rect = anchorEl.getBoundingClientRect()
  const box = el.getBoundingClientRect()
  let left = rect.right - box.width
  let top = rect.bottom + 6
  if (left < 8) left = 8
  if (top + box.height > window.innerHeight - 8) top = Math.max(8, rect.top - box.height - 6)
  position.left = `${left}px`
  position.top = `${top}px`
}

// 触发按钮自身的 pointerdown 不应关闭菜单，否则同一按钮无法再点一次收起。
function onPointerDown(event) {
  if (menuRef.value && menuRef.value.contains(event.target)) return
  if (props.anchor && props.anchor.contains(event.target)) return
  emit('close')
}

function onKeydown(event) {
  if (event.key === 'Escape') emit('close')
}

function bindListeners(on) {
  if (on) {
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeydown)
  } else {
    document.removeEventListener('pointerdown', onPointerDown)
    document.removeEventListener('keydown', onKeydown)
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (!isOpen) {
      bindListeners(false)
      return
    }
    place()
    bindListeners(true)
  },
  { immediate: true },
)

// 锚点变化（例如从行菜单切到批量按钮）时重新定位，菜单保持打开。
watch(
  () => props.anchor,
  () => {
    if (props.open) place()
  },
)

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onPointerDown)
  document.removeEventListener('keydown', onKeydown)
})

function pick(item) {
  emit('select', item.key)
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="props.open"
      ref="menuRef"
      class="qm-menu"
      role="menu"
      :style="{ top: position.top, left: position.left }"
    >
      <template v-for="item in props.items" :key="item.key || 'sep'">
        <div v-if="item.separator" class="qm-menu-sep" role="separator"></div>
        <button
          v-else
          type="button"
          role="menuitem"
          class="qm-menu-item"
          :class="{ 'is-danger': item.danger }"
          @click="pick(item)"
        >{{ item.label }}</button>
      </template>
    </div>
  </Teleport>
</template>
