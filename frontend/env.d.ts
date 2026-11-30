/// <reference types="vite/client" />

/** markdown-it-texmath 未随包提供类型声明，此处按其插件签名补最小声明。 */
declare module 'markdown-it-texmath' {
  import type { PluginWithOptions } from 'markdown-it'

  export interface TexmathOptions {
    engine: unknown
    delimiters?: 'dollars' | 'brackets' | 'dollars-and-brackets' | 'gitlab'
    katexOptions?: Record<string, unknown>
  }

  const texmath: PluginWithOptions<TexmathOptions>
  export default texmath
}
