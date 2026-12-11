/** Markdown 代码着色：内置逐行扫描，避免为渲染质量引入高亮库、主题包与远程字体。 */

interface LangRule {
  keywords: readonly string[]
  /** 行注释前缀，空串表示不识别。 */
  lineComment: string
  /** 是否识别 C 风格块注释（跨行由调用方维护状态）。 */
  blockComment: boolean
}

const RULES: Record<string, LangRule> = {
  ts: {
    keywords:
      'const let var function return if else for while do import from export default new class extends implements interface type enum as await async of in typeof instanceof try catch finally throw switch case break continue delete void null undefined true false this super readonly public private protected static get set keyof never unknown any satisfies'.split(
        ' ',
      ),
    lineComment: '//',
    blockComment: true,
  },
  js: {
    keywords:
      'const let var function return if else for while do import from export default new class extends await async of in typeof instanceof try catch finally throw switch case break continue delete void null undefined true false this super'.split(
        ' ',
      ),
    lineComment: '//',
    blockComment: true,
  },
  py: {
    keywords:
      'def class return if elif else for while import from as with try except finally raise lambda yield in not and or is None True False async await pass break continue global nonlocal assert del self'.split(
        ' ',
      ),
    lineComment: '#',
    blockComment: false,
  },
  sql: {
    keywords:
      'select from where join left right inner outer full on group by order limit offset insert into values update set delete create table primary key foreign references not null default index unique and or as distinct count sum avg min max case when then else end having union all asc desc exists between like'.split(
        ' ',
      ),
    lineComment: '--',
    blockComment: true,
  },
  json: {
    keywords: 'true false null'.split(' '),
    lineComment: '',
    blockComment: false,
  },
  bash: {
    keywords:
      'if then else elif fi for do done while until case esac function return local export echo cd source exit'.split(' '),
    lineComment: '#',
    blockComment: false,
  },
  css: {
    keywords: 'important inherit initial unset var calc url media import'.split(' '),
    lineComment: '',
    blockComment: true,
  },
}

const TEXT_RULE: LangRule = { keywords: [], lineComment: '', blockComment: false }

/** 语言别名归一：围栏标记常写成 jsx / shell / mysql，统一到着色规则键。 */
const ALIASES: Record<string, string> = {
  ts: 'ts',
  typescript: 'ts',
  tsx: 'ts',
  js: 'js',
  javascript: 'js',
  jsx: 'js',
  mjs: 'js',
  py: 'py',
  python: 'py',
  sql: 'sql',
  mysql: 'sql',
  pgsql: 'sql',
  json: 'json',
  jsonc: 'json',
  bash: 'bash',
  sh: 'bash',
  shell: 'bash',
  zsh: 'bash',
  css: 'css',
  scss: 'css',
  text: 'text',
  plaintext: 'text',
  txt: 'text',
}

interface ScanState {
  inBlock: boolean
}

/** 粘性正则：逐字符定位而不切字符串，长代码块在实时预览里逐块重算也不会拖慢输入。 */
const WORD_RE = /[A-Za-z_$][\w$]*/y
const NUM_RE = /\d[\d_]*(?:\.\d+)?/y

function escapeHtml(text: string): string {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

function wrap(cls: string, text: string): string {
  return `<span class="tk-${cls}">${escapeHtml(text)}</span>`
}

/** 词表按语言缓存：逐行重建 Set 会让长代码块多出几十次无谓分配。 */
const KEYWORD_SETS = new Map<LangRule, Set<string>>()

function keywordsOf(rule: LangRule): Set<string> {
  const cached = KEYWORD_SETS.get(rule)
  if (cached) return cached
  const set = new Set(rule.keywords)
  KEYWORD_SETS.set(rule, set)
  return set
}

/** 扫描单行：注释 / 字符串 / 数字 / 关键字 / 调用名按序切分，未命中的字符原样保留。 */
function scanLine(line: string, rule: LangRule, state: ScanState, lang: string): string {
  const keywords = keywordsOf(rule)
  let out = ''
  let i = 0
  while (i < line.length) {
    if (rule.lineComment && line.startsWith(rule.lineComment, i)) {
      out += wrap('com', line.slice(i))
      break
    }
    if (rule.blockComment && line.startsWith('/*', i)) {
      const end = line.indexOf('*/', i + 2)
      if (end === -1) {
        state.inBlock = true
        out += wrap('com', line.slice(i))
        break
      }
      out += wrap('com', line.slice(i, end + 2))
      i = end + 2
      continue
    }

    const ch = line[i]
    if (ch === '"' || ch === "'" || ch === '`') {
      let j = i + 1
      while (j < line.length && line[j] !== ch) {
        if (line[j] === '\\') j += 1
        j += 1
      }
      const literal = line.slice(i, j + 1)
      const isKey = lang === 'json' && ch === '"' && line[j + 1] === ':'
      out += wrap(isKey ? 'attr' : 'str', literal)
      i = j + 1
      continue
    }

    WORD_RE.lastIndex = i
    const word = WORD_RE.exec(line)
    if (word) {
      const text = word[0]
      const next = line[i + text.length]
      if (keywords.has(text.toLowerCase())) out += wrap('key', text)
      else if (next === '(') out += wrap('fn', text)
      else out += escapeHtml(text)
      i += text.length
      continue
    }

    NUM_RE.lastIndex = i
    const num = NUM_RE.exec(line)
    if (num) {
      out += wrap('num', num[0])
      i += num[0].length
      continue
    }

    out += escapeHtml(ch)
    i += 1
  }
  return out
}

export function normalizeLang(raw: string): string {
  const key = raw.trim().toLowerCase().replace(/^language-/, '')
  if (!key) return 'text'
  return ALIASES[key] ?? (RULES[key] ? key : 'text')
}

/**
 * 把代码块切成带行号的行：行号由 CSS `content: attr(data-n)` 渲染，
 * 选中文本时不会带上行号，复制仍拿到纯源码。
 */
export function highlightCode(code: string, lang: string): string {
  const rule = RULES[lang] ?? TEXT_RULE
  const state: ScanState = { inBlock: false }
  return code
    .split('\n')
    .map((line, index) => {
      let body: string
      if (state.inBlock) {
        const end = line.indexOf('*/')
        if (end === -1) {
          body = wrap('com', line)
        } else {
          state.inBlock = false
          body = wrap('com', line.slice(0, end + 2)) + scanLine(line.slice(end + 2), rule, state, lang)
        }
      } else {
        body = scanLine(line, rule, state, lang)
      }
      return `<span class="qm-line" data-n="${index + 1}">${body}</span>`
    })
    .join('')
}
