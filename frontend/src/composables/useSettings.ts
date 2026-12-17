/** 全局界面设置：主题、阅读字号、默认打开方式与导入策略；模块级单例，保存在 localStorage，重载后恢复。 */
import { reactive } from 'vue'

export type ThemeMode = 'light' | 'dark' | 'system'
export type ReadingSize = 'small' | 'standard' | 'large' | 'xlarge'
export type OpenMode = 'preview' | 'edit'

export interface SettingsState {
  theme: ThemeMode
  readingSize: ReadingSize
  defaultMode: OpenMode
  skipExisting: boolean
}

/** 阅读字号四档：标准档 16px 为中文长文正文起始字号（桌面推荐 16px，见 docs/DESIGN.md 第 20 节）；默认取标准档。 */
export const READING_SIZE_PX: Record<ReadingSize, string> = {
  small: '13px',
  standard: '16px',
  large: '19px',
  xlarge: '22px',
}

const STORAGE_KEY = 'qmark.settings'
const THEMES: ThemeMode[] = ['light', 'dark', 'system']
const SIZES: ReadingSize[] = ['small', 'standard', 'large', 'xlarge']
const MODES: OpenMode[] = ['preview', 'edit']

const DEFAULTS: SettingsState = {
  theme: 'system',
  readingSize: 'standard',
  defaultMode: 'preview',
  skipExisting: true,
}

const media = window.matchMedia('(prefers-color-scheme: dark)')

/** 逐字段校验，损坏或旧版本的结构只回落该项，不整份丢弃。 */
function load(): SettingsState {
  try {
    const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}') as Partial<SettingsState>
    return {
      theme: THEMES.includes(raw.theme as ThemeMode) ? (raw.theme as ThemeMode) : DEFAULTS.theme,
      readingSize: SIZES.includes(raw.readingSize as ReadingSize)
        ? (raw.readingSize as ReadingSize)
        : DEFAULTS.readingSize,
      defaultMode: MODES.includes(raw.defaultMode as OpenMode)
        ? (raw.defaultMode as OpenMode)
        : DEFAULTS.defaultMode,
      skipExisting: typeof raw.skipExisting === 'boolean' ? raw.skipExisting : DEFAULTS.skipExisting,
    }
  } catch {
    return { ...DEFAULTS }
  }
}

const settings = reactive<SettingsState>(load())

/** 深色令牌由 html[data-theme="dark"] 承载；「跟随系统」在这里解析成具体值。 */
function applyTheme(): void {
  const resolved = settings.theme === 'system' ? (media.matches ? 'dark' : 'light') : settings.theme
  document.documentElement.dataset.theme = resolved
}

/** 阅读字号只写 --reading-size；正文与题目阅读面随它缩放，界面控件不随之缩放。 */
function applyReadingSize(): void {
  document.documentElement.style.setProperty('--reading-size', READING_SIZE_PX[settings.readingSize])
}

function persist(): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings))
  } catch {
    // 存储不可用时只影响下次启动的恢复，本次会话仍按已选值生效
  }
}

function applySettings(): void {
  applyTheme()
  applyReadingSize()
}

export function setTheme(value: ThemeMode): void {
  settings.theme = value
  applyTheme()
  persist()
}

export function setReadingSize(value: ReadingSize): void {
  settings.readingSize = value
  applyReadingSize()
  persist()
}

export function setDefaultMode(value: OpenMode): void {
  settings.defaultMode = value
  persist()
}

export function setSkipExisting(value: boolean): void {
  settings.skipExisting = value
  persist()
}

media.addEventListener('change', () => {
  if (settings.theme === 'system') applyTheme()
})

applySettings()

export function useSettings() {
  return {
    settings,
    setTheme,
    setReadingSize,
    setDefaultMode,
    setSkipExisting,
  }
}
