/** 文档区拖拽导入：拖放到指定容器内接收文件与目录，展开后交给调用方处理。 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Ref } from 'vue'

export interface FileDropOptions {
  /** 拖放落点容器；落点外不接收，避免整窗铺开遮罩。 */
  target: Ref<HTMLElement | null>
  /** 取得拖入文件后回调；仅在有文件时触发。 */
  onFiles: (files: File[]) => void | Promise<void>
  /** 返回 true 时忽略拖放且不显示遮罩（如导入进行中）。 */
  isBusy?: () => boolean
}

/** 隐藏项与目录导入规则一致：路径段以点开头即视为隐藏目录。 */
function isHidden(name: string): boolean {
  return name.startsWith('.')
}

function readFile(entry: FileSystemFileEntry): Promise<File | null> {
  return new Promise((resolve) => entry.file(resolve, () => resolve(null)))
}

/** readEntries 每次只返回一批（浏览器限制），需读到空批为止。 */
function readBatch(reader: FileSystemDirectoryReader): Promise<FileSystemEntry[]> {
  return new Promise((resolve) => reader.readEntries(resolve, () => resolve([])))
}

/** 递归展开目录条目，跳过隐藏目录与不可读文件。 */
async function walk(entry: FileSystemEntry, out: File[]): Promise<void> {
  if (isHidden(entry.name)) return
  if (entry.isFile) {
    const file = await readFile(entry as FileSystemFileEntry)
    if (file) out.push(file)
    return
  }
  if (!entry.isDirectory) return
  const reader = (entry as FileSystemDirectoryEntry).createReader()
  for (;;) {
    const batch = await readBatch(reader)
    if (!batch.length) break
    for (const child of batch) await walk(child, out)
  }
}

/** 同步取出条目：拖放事件返回后 items 会被清空，异步再取已丢失。 */
async function collect(transfer: DataTransfer): Promise<File[]> {
  const roots = [...transfer.items]
    .filter((item) => item.kind === 'file')
    .map((item) => item.webkitGetAsEntry?.() ?? null)
    .filter((entry): entry is FileSystemEntry => entry !== null)
  if (!roots.length) return [...transfer.files]
  const files: File[] = []
  for (const root of roots) await walk(root, files)
  return files
}

function carriesFiles(event: DragEvent): boolean {
  const types = event.dataTransfer?.types
  return !!types && [...types].includes('Files')
}

/**
 * 在指定容器内接管拖放：拖入时置 `dragging` 供视图显示遮罩，落下后解析出文件列表。
 * 遮罩需 pointer-events: none，拖放事件才能继续落到容器监听；容器外的拖放只拦浏览器默认行为。
 */
export function useFileDrop({ target, onFiles, isBusy }: FileDropOptions): { dragging: Ref<boolean> } {
  const dragging = ref(false)
  // 指针移过子元素会连续触发 enter/leave，用计数避免遮罩闪烁。
  let depth = 0

  function reset(): void {
    depth = 0
    dragging.value = false
  }

  function onDragEnter(event: DragEvent): void {
    if (!carriesFiles(event) || isBusy?.()) return
    event.preventDefault()
    depth += 1
    dragging.value = true
  }

  /** dragenter 阶段个别浏览器拿不到 types，dragover 兜底进入拖入态。 */
  function onDragOver(event: DragEvent): void {
    if (!dragging.value) {
      if (!carriesFiles(event) || isBusy?.()) return
      depth = 1
      dragging.value = true
    }
    event.preventDefault()
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy'
  }

  /** 指针是否仍在容器矩形内：用于区分「容器内移到子元素」与「移出容器」。 */
  function containsPoint(el: HTMLElement, x: number, y: number): boolean {
    const rect = el.getBoundingClientRect()
    return x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom
  }

  function onDragLeave(event: DragEvent): void {
    if (!dragging.value) return
    depth = Math.max(0, depth - 1)
    const el = target.value
    if (el && containsPoint(el, event.clientX, event.clientY)) {
      // 仍在容器内只是换了子元素：保底把计数拉回，避免遮罩抖动消失
      if (depth === 0) depth = 1
      return
    }
    reset()
  }

  async function onDrop(event: DragEvent): Promise<void> {
    const transfer = event.dataTransfer
    if (!carriesFiles(event)) return
    event.preventDefault()
    reset()
    if (!transfer || isBusy?.()) return
    const files = await collect(transfer)
    if (files.length) await onFiles(files)
  }

  function isInside(event: DragEvent): boolean {
    const el = target.value
    return !!el && event.target instanceof Node && el.contains(event.target)
  }

  /**
   * 容器外的拖放：拦下默认行为避免浏览器打开文件，但不导入。
   * 容器内的事件会冒泡到此，必须直接放行，否则会把拖入态清掉。
   */
  function guardDrop(event: DragEvent): void {
    if (!carriesFiles(event)) return
    event.preventDefault()
    if (!isInside(event)) reset()
  }

  let bound: HTMLElement | null = null

  function unbind(): void {
    if (!bound) return
    bound.removeEventListener('dragenter', onDragEnter)
    bound.removeEventListener('dragover', onDragOver)
    bound.removeEventListener('dragleave', onDragLeave)
    bound.removeEventListener('drop', onDrop)
    bound = null
  }

  // 元素 ref 可能在挂载后才稳定（如被 v-if 包裹），随 target 变化重新绑定。
  function bind(el: HTMLElement | null): void {
    if (el === bound) return
    unbind()
    if (!el) return
    el.addEventListener('dragenter', onDragEnter)
    el.addEventListener('dragover', onDragOver)
    el.addEventListener('dragleave', onDragLeave)
    el.addEventListener('drop', onDrop)
    bound = el
  }

  watch(target, (el) => bind(el), { flush: 'post' })

  onMounted(() => {
    bind(target.value)
    window.addEventListener('dragover', guardDrop)
    window.addEventListener('drop', guardDrop)
    window.addEventListener('dragend', reset)
  })

  onBeforeUnmount(() => {
    unbind()
    window.removeEventListener('dragover', guardDrop)
    window.removeEventListener('drop', guardDrop)
    window.removeEventListener('dragend', reset)
  })

  return { dragging }
}
