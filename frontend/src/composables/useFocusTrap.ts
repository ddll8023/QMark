/**
 * 全局模态焦点托管：统一覆盖全部自带 aria-modal="true" 的弹窗、抽屉与居中面板。
 *
 * 设计目标（对应组件审查 F6）：
 * 1. Tab / Shift+Tab 在栈顶模态内循环，键盘焦点不再逃到遮罩后的背景元素；
 * 2. 每个模态关闭（节点卸载或 aria-modal 取消）后，把焦点归还给打开它之前的触发元素；
 * 3. 模态内通过 Teleport 锚定到 body 的临时浮层（下拉菜单、筛选浮层、右键菜单、轻提示、toast）
 *    在 Tab 时仍归浮层自身管理，不拦截，焦点落回 body 时再拉回模态内；
 * 4. 多层模态叠加时只约束最上层，关闭后焦点回到下一层或原触发元素。
 *
 * 用法：在应用根组件（App.vue）的 setup 中调用一次 `useModalFocusTrap()` 即可，弹窗组件无需改动。
 */
import { onBeforeUnmount, onMounted } from 'vue'

/** 模态内可聚焦候选；与浏览器 Tab 顺序一致（排除 disabled、tabindex=-1 与隐藏输入）。 */
const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
  '[contenteditable="true"]',
].join(', ')

/** 视觉上属于模态内操作、DOM 却 Teleport 到 body 的浮层：焦点可短暂离开模态，不强行拉回。 */
const ESCAPE_LAYER_SELECTOR = '.qm-select-menu, .qm-filter-pop, .qm-context-menu, .qm-tip, .qm-toasts'

interface ModalRecord {
  el: HTMLElement
  /** 打开该模态前的焦点元素，关闭时归还 */
  returnTo: HTMLElement | null
}

/** 元素当前是否真正显示在页面上（v-show 隐藏或已卸载时返回 false）。 */
function isVisible(el: HTMLElement): boolean {
  return el.isConnected && el.getClientRects().length > 0
}

/** 收集节点内新出现的模态根（含节点自身）。 */
function collectModals(node: Node): HTMLElement[] {
  if (!(node instanceof Element)) return []
  const found: HTMLElement[] = []
  if (node instanceof HTMLElement && node.getAttribute('aria-modal') === 'true') found.push(node)
  if (node.firstElementChild) {
    node.querySelectorAll<HTMLElement>('[aria-modal="true"]').forEach((el) => found.push(el))
  }
  return found
}

/** 模态内按文档顺序列出可聚焦元素。 */
function focusablesIn(root: HTMLElement): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)].filter((el) => {
    if (el.getClientRects().length === 0) return false
    return window.getComputedStyle(el).visibility !== 'hidden'
  })
}

export function useModalFocusTrap(): void {
  /** 打开的模态栈：后进先出，只约束栈顶。 */
  const stack: ModalRecord[] = []
  /** 最近一次获得焦点的元素：用于模态节点自聚焦早于观察回调时兜底归还目标。 */
  let lastFocused: HTMLElement | null = null
  /** 最近一次位于任何已打开模态之外的焦点元素：嵌套弹窗打开时序错位时的最后兜底。 */
  let lastFocusedOutside: HTMLElement | null = null
  let observer: MutationObserver | null = null
  let disposed = false

  function topModal(): ModalRecord | null {
    for (let i = stack.length - 1; i >= 0; i -= 1) {
      if (!isVisible(stack[i].el)) stack.splice(i, 1)
    }
    return stack.length ? stack[stack.length - 1] : null
  }

  /** 打开前的焦点元素：优先当前焦点（不在新模态内且不是 body），否则回退到最近一次模态外焦点。 */
  function resolveReturnTarget(el: HTMLElement): HTMLElement | null {
    const active = document.activeElement as HTMLElement | null
    if (active && active !== document.body && !el.contains(active)) return active
    if (lastFocusedOutside && lastFocusedOutside.isConnected && !el.contains(lastFocusedOutside)) return lastFocusedOutside
    if (lastFocused && lastFocused !== document.body && !el.contains(lastFocused)) return lastFocused
    return null
  }

  function pushModal(el: HTMLElement): void {
    if (stack.some((item) => item.el === el)) return
    stack.push({ el, returnTo: resolveReturnTarget(el) })
  }

  /** 弹出已不可见的模态；若焦点随关闭落到 body，则归还到触发元素或下一层模态。 */
  function popIfGone(record: ModalRecord): void {
    const index = stack.indexOf(record)
    if (index < 0) return
    stack.splice(index, 1)
    const active = document.activeElement as HTMLElement | null
    const fellOut = !active || active === document.body || record.el.contains(active)
    if (!fellOut) return
    const next = topModal()
    const target = record.returnTo
    if (target && target.isConnected && (!next || next.el.contains(target))) {
      target.focus()
      return
    }
    if (next) {
      const items = focusablesIn(next.el)
      if (items.length) items[0].focus()
      else next.el.focus()
    }
  }

  /** 把焦点拉回栈顶模态内最近一次焦点位置，找不到就落到首个可聚焦元素或模态容器。 */
  function pullFocusBack(record: ModalRecord, preferLast: boolean): void {
    const items = focusablesIn(record.el)
    const last = lastFocused && record.el.contains(lastFocused) && lastFocused.isConnected ? lastFocused : null
    if (preferLast && last) {
      last.focus()
      return
    }
    if (items.length) {
      items[0].focus()
      return
    }
    if (record.el.tabIndex < 0) record.el.setAttribute('tabindex', '-1')
    record.el.focus()
  }

  function onKeydown(event: KeyboardEvent): void {
    if (event.key !== 'Tab') return
    const top = topModal()
    if (!top) return
    const active = document.activeElement as HTMLElement | null
    // 焦点在锚定浮层内：Tab 交给浮层自己收尾（QmSelect 等会自行收起并归还触发点）
    if (active && active.closest(ESCAPE_LAYER_SELECTOR)) {
      window.setTimeout(() => ensureInside(), 0)
      return
    }
    const items = focusablesIn(top.el)
    if (!items.length) {
      event.preventDefault()
      pullFocusBack(top, false)
      return
    }
    const first = items[0]
    const last = items[items.length - 1]
    if (!active || active === top.el || !top.el.contains(active)) {
      event.preventDefault()
      ;(event.shiftKey ? last : first).focus()
      return
    }
    if (event.shiftKey && active === first) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && active === last) {
      event.preventDefault()
      first.focus()
    }
  }

  /** 浮层收起后若焦点悬空（body），把它放回模态内。 */
  function ensureInside(): void {
    if (disposed) return
    const top = topModal()
    if (!top) return
    const active = document.activeElement
    if (active && active !== document.body && top.el.contains(active)) return
    pullFocusBack(top, true)
  }

  function onFocusIn(event: FocusEvent): void {
    const target = event.target
    if (!(target instanceof HTMLElement) || target === document.body) return
    lastFocused = target
    const insideAnyModal = stack.some((item) => item.el.contains(target))
    if (!insideAnyModal) lastFocusedOutside = target
    const top = topModal()
    if (!top) return
    if (top.el.contains(target)) return
    if (target.closest(ESCAPE_LAYER_SELECTOR)) return
    // 焦点被移到模态之外的非浮层元素：拉回栈顶
    pullFocusBack(top, true)
  }

  function handleMutations(records: MutationRecord[]): void {
    if (disposed) return
    // 先处理移除与属性变化，再处理新增，避免「关旧开新」同一批变更时顺序颠倒
    const added: Node[] = []
    for (const record of records) {
      if (record.type === 'attributes') {
        const el = record.target
        if (!(el instanceof HTMLElement)) continue
        if (el.getAttribute('aria-modal') === 'true') continue
        const existing = stack.find((item) => item.el === el)
        if (existing) popIfGone(existing)
        continue
      }
      record.removedNodes.forEach((node) => {
        if (!(node instanceof Element)) return
        const gone: HTMLElement[] = []
        if (node instanceof HTMLElement && node.getAttribute('aria-modal') === 'true') gone.push(node)
        node.querySelectorAll<HTMLElement>('[aria-modal="true"]').forEach((el) => gone.push(el))
        gone.forEach((el) => {
          const item = stack.find((entry) => entry.el === el)
          if (item) popIfGone(item)
        })
      })
      record.addedNodes.forEach((node) => added.push(node))
    }
    for (const node of added) {
      collectModals(node).forEach(pushModal)
    }
  }

  function onBeforeUnmountHandler(): void {
    disposed = true
    observer?.disconnect()
    observer = null
    window.removeEventListener('keydown', onKeydown, true)
    document.removeEventListener('focusin', onFocusIn, true)
  }

  onMounted(() => {
    // 挂载时可能已有初始模态（极少），先收编
    document.querySelectorAll<HTMLElement>('[aria-modal="true"]').forEach(pushModal)
    observer = new MutationObserver(handleMutations)
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['aria-modal'],
    })
    window.addEventListener('keydown', onKeydown, true)
    document.addEventListener('focusin', onFocusIn, true)
  })

  onBeforeUnmount(onBeforeUnmountHandler)
}
