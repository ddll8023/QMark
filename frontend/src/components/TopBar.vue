<!-- 顶部栏：知识库、题库与书库的模块切换，右侧个人菜单收纳回收站、设置与退出登录；菜单锚定在按钮下方，点击外部、Esc 或 Tab 关闭。 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref } from 'vue'
import { useTrash } from '../composables/useTrash'

type NavKey = 'kb' | 'qb' | 'books'

const props = defineProps<{ module: NavKey; username: string }>()

const emit = defineEmits<{
  switch: [key: NavKey]
  home: []
  'open-trash': []
  'open-settings': []
  'sign-out': []
}>()

const { count, load } = useTrash()
const menuOpen = ref(false)
const userRef = ref<HTMLElement | null>(null)
const menuRef = ref<HTMLElement | null>(null)

const NAV: { key: NavKey; label: string }[] = [
  { key: 'kb', label: '知识库' },
  { key: 'qb', label: '题库' },
  { key: 'books', label: '书库' },
]

/** 打开菜单时强制刷新回收站计数：其他视图的软删除不会回写单例，缓存值会偏小。 */
async function openMenu(): Promise<void> {
  if (menuOpen.value) return
  menuOpen.value = true
  void load(true)
  await nextTick()
  focusableItems()[0]?.focus()
  window.addEventListener('mousedown', onOutside, true)
  window.addEventListener('keydown', onKeydown, true)
}

function closeMenu(restoreFocus = false): void {
  if (!menuOpen.value) return
  menuOpen.value = false
  window.removeEventListener('mousedown', onOutside, true)
  window.removeEventListener('keydown', onKeydown, true)
  if (restoreFocus) userRef.value?.querySelector('button')?.focus()
}

function toggleMenu(): void {
  if (menuOpen.value) closeMenu(true)
  else void openMenu()
}

/** 菜单内可用项：跳过禁用项，参与键盘循环。 */
function focusableItems(): HTMLElement[] {
  const nodes = menuRef.value?.querySelectorAll<HTMLElement>('[role="menuitem"]:not([disabled])')
  return nodes ? [...nodes] : []
}

function onOutside(event: MouseEvent): void {
  const target = event.target as Node
  if (menuRef.value?.contains(target) || userRef.value?.contains(target)) return
  closeMenu()
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    event.stopPropagation()
    closeMenu(true)
    return
  }
  // Tab 离开菜单：关闭并放行原生 Tab 顺序，不把焦点拉回触发器
  if (event.key === 'Tab') {
    closeMenu()
    return
  }
  if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
  const items = focusableItems()
  if (!items.length) return
  event.preventDefault()
  const index = items.indexOf(document.activeElement as HTMLElement)
  const step = event.key === 'ArrowDown' ? 1 : -1
  items[(index + step + items.length) % items.length]?.focus()
}

function openTrash(): void {
  closeMenu()
  emit('open-trash')
}

/** 设置与回收站同为全局入口：先收菜单再上报，避免菜单留在弹窗后面。 */
function openSettings(): void {
  closeMenu()
  emit('open-settings')
}

/** 先收菜单再上报：退出后整个工作台卸载，菜单不应留在 DOM 里。 */
function signOut(): void {
  closeMenu()
  emit('sign-out')
}

onBeforeUnmount(() => closeMenu())
</script>

<template>
  <header class="qm-topbar">
    <div class="qm-topbar-inner">
      <button type="button" class="qm-brand" aria-label="回到知识库列表" @click="emit('home')">
        <span class="qm-brand-mark" aria-hidden="true">Q</span>
        <span class="qm-brand-name">QMark</span>
      </button>

      <nav class="qm-tabs" aria-label="主导航">
        <button
          v-for="item in NAV"
          :key="item.key"
          type="button"
          class="qm-tab"
          :aria-current="props.module === item.key ? 'page' : undefined"
          @click="emit('switch', item.key)"
        >{{ item.label }}</button>
      </nav>

      <span class="qm-spacer"></span>

      <div ref="userRef" class="qm-user-wrap">
        <button
          type="button"
          class="qm-user"
          :aria-expanded="menuOpen"
          aria-haspopup="menu"
          aria-label="个人"
          @click="toggleMenu"
        >
          <span class="qm-avatar" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="8" r="3.6" />
              <path d="M4.5 20c1.4-3.6 4.2-5.4 7.5-5.4S18.1 16.4 19.5 20" />
            </svg>
          </span>
          <span class="qm-user-label">个人</span>
          <svg class="qm-chev" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="m2.5 4.5 3.5 3.5 3.5-3.5" />
          </svg>
        </button>

        <div v-if="menuOpen" ref="menuRef" class="qm-usermenu" role="menu" aria-label="个人菜单">
          <div class="qm-usermenu-head">
            <span class="qm-avatar" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="8" r="3.6" />
                <path d="M4.5 20c1.4-3.6 4.2-5.4 7.5-5.4S18.1 16.4 19.5 20" />
              </svg>
            </span>
            <span class="qm-usermenu-who">
              <strong>{{ props.username }}</strong>
              <span>已登录</span>
            </span>
          </div>
          <div class="qm-usermenu-sep" role="separator"></div>

          <button type="button" role="menuitem" class="qm-usermenu-item" @click="openTrash">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M4 7h16M9 7V5h6v2M6 7l1 13h10l1-13" />
              <path d="M10 11v6M14 11v6" />
            </svg>
            回收站
            <span v-if="count > 0" class="qm-count">{{ count }}</span>
          </button>
          <button type="button" role="menuitem" class="qm-usermenu-item" @click="openSettings">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5 2 2 0 1 1-4 0 1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1 2 2 0 1 1 0-4 1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.5 2 2 0 1 1 4 0 1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.5 1 2 2 0 1 1 0 4 1.7 1.7 0 0 0-1.5 1z" />
            </svg>
            设置
          </button>

          <div class="qm-usermenu-sep" role="separator"></div>
          <button type="button" role="menuitem" class="qm-usermenu-item" @click="signOut">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M14 5H6v14h8" />
              <path d="M11 12h9M17 9l3 3-3 3" />
            </svg>
            退出登录
          </button>
        </div>
      </div>
    </div>
  </header>
</template>
