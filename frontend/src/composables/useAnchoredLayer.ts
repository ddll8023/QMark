/**
 * 锚定浮层的定位与关闭逻辑：触发器测量、上下可用空间夹取、fixed 定位、
 * 外部 pointerdown 与 Esc 关闭、滚动与 resize 跟随、关闭后焦点归还。
 * QmSelect 的菜单与 QmFilterPopover 共用这一份，避免两处各写一套定位。
 * 嵌套浮层的 Esc 只关闭栈顶层：内层浮层自己处理掉按键后，外层不会跟着一起关。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

export interface AnchoredLayerOptions {
  /** 浮层高度上限（px）：可用空间更宽裕时也不超过它。 */
  maxHeight: number
  /** 期望内容高度（px）：下方放不下且上方更宽裕时据此决定向上展开。 */
  contentHeight: () => number
  /** 上下两侧都不足时的最小可读高度（px），低于它就靠浮层内部滚动。 */
  minHeight: number
  /** 浮层层级。 */
  zIndex: number
  /** 浮层与触发器的间距（px）。 */
  gap?: number
  /** 浮层宽度：数值或取值函数，省略则跟随触发器宽度。 */
  width?: number | (() => number)
  /** 额外算作「浮层内部」的判定：子浮层 Teleport 到 body 后，点它不应关闭本层。 */
  isInside?: (target: Node) => boolean
}

/** 浮层与视口边缘的最小留白（px）。 */
const EDGE = 8

/**
 * 已打开的浮层栈：Esc 只关闭最上层。
 * 各层各自在 document 上监听 keydown，同一节点的监听器按注册顺序全部执行，
 * 不加这层判定时按一次 Esc 会把嵌套的内外两层一起关掉。
 */
const openLayers: symbol[] = []

/**
 * 居中面板等非锚定浮层登记到同一份栈：打开时占位、关闭时让出。
 * 返回释放函数，关闭时调用。
 */
export function occupyLayer(): () => void {
  const token = Symbol('layer')
  openLayers.push(token)
  return () => {
    const index = openLayers.indexOf(token)
    if (index >= 0) openLayers.splice(index, 1)
  }
}

/** 是否锚定浮层（下拉菜单、筛选弹层等）或居中面板正处于打开状态：供页面级快捷键避让。 */
export function hasOpenLayer(): boolean {
  return openLayers.length > 0
}

export function useAnchoredLayer(options: AnchoredLayerOptions) {
  const open = ref(false)
  const triggerRef = ref<HTMLElement | null>(null)
  const layerRef = ref<HTMLElement | null>(null)
  const position = ref({ left: 0, top: 0, width: 0, up: false, maxHeight: options.maxHeight })
  const gap = options.gap ?? 6
  const token = Symbol('layer')

  const layerStyle = computed(() => {
    const box = position.value
    return {
      left: `${box.left}px`,
      top: `${box.top}px`,
      width: `${box.width}px`,
      maxHeight: `${box.maxHeight}px`,
      zIndex: options.zIndex,
      // 向上展开用自身高度回退，避免先渲染再测量造成跳动。
      transform: box.up ? 'translateY(-100%)' : 'none',
    }
  })

  /** 按触发器位置定位；下方放不下且上方更宽裕时向上展开，上限取两侧可用高度的较大值。 */
  function measure(): void {
    const trigger = triggerRef.value
    if (!trigger) return
    const rect = trigger.getBoundingClientRect()
    const width = typeof options.width === 'function' ? options.width() : (options.width ?? rect.width)
    const contentHeight = Math.min(options.maxHeight, options.contentHeight())
    const below = window.innerHeight - rect.bottom - gap - EDGE
    const above = rect.top - gap - EDGE
    const up = below < contentHeight && above > below
    position.value = {
      left: Math.min(Math.max(EDGE, rect.left), Math.max(EDGE, window.innerWidth - width - EDGE)),
      top: up ? rect.top - gap : rect.bottom + gap,
      width,
      up,
      // 两侧都不足时收缩为内部滚动，而不是先渲染再溢出视口
      maxHeight: Math.max(options.minHeight, Math.min(options.maxHeight, Math.max(below, above))),
    }
  }

  async function show(): Promise<void> {
    measure()
    // 重复 show 只重新定位，不重复入栈，否则 Esc 判定会错位
    if (!open.value) {
      open.value = true
      openLayers.push(token)
    }
    await nextTick()
  }

  function leave(): void {
    const index = openLayers.indexOf(token)
    if (index >= 0) openLayers.splice(index, 1)
  }

  function hide(restoreFocus: boolean): void {
    if (!open.value) return
    open.value = false
    leave()
    if (restoreFocus) triggerRef.value?.focus()
  }

  function toggle(): void {
    if (open.value) hide(true)
    else void show()
  }

  function contains(target: Node): boolean {
    if (triggerRef.value?.contains(target) || layerRef.value?.contains(target)) return true
    return options.isInside ? options.isInside(target) : false
  }

  function onPointerDown(event: PointerEvent): void {
    if (!open.value || contains(event.target as Node)) return
    hide(false)
  }

  function onKeyDown(event: KeyboardEvent): void {
    // 栈顶不是本层时说明上层浮层还开着，这一下 Esc 归它
    if (open.value && event.key === 'Escape' && openLayers[openLayers.length - 1] === token) hide(true)
  }

  function onViewportChange(): void {
    if (open.value) measure()
  }

  onMounted(() => {
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    // capture 阶段接滚动：弹窗正文滚动不会冒泡到 window。
    window.addEventListener('scroll', onViewportChange, true)
    window.addEventListener('resize', onViewportChange)
  })

  onBeforeUnmount(() => {
    document.removeEventListener('pointerdown', onPointerDown)
    document.removeEventListener('keydown', onKeyDown)
    window.removeEventListener('scroll', onViewportChange, true)
    window.removeEventListener('resize', onViewportChange)
    // 浮层开着就被卸载时也要让出栈位，否则它会一直挡在栈顶、其余浮层再也收不到 Esc
    leave()
  })

  return { open, triggerRef, layerRef, layerStyle, measure, show, hide, toggle, contains }
}
