import 'react'
import 'axios'

declare module '*.css' {
  const css: string
  export default css
}

declare global {
  interface ImportMetaEnv {
    readonly DEV: boolean
    readonly PROD: boolean
    readonly [key: string]: boolean | string | undefined
  }

  interface ImportMeta {
    readonly env: ImportMetaEnv
    readonly hot?: {
      decline: () => void
    }
  }
}

declare module 'axios' {
  interface AxiosRequestConfig {
    /** Petición que la pantalla hace sola (sondeos): sin empresa elegida no abre el selector del superadmin. */
    deFondo?: boolean
  }
}

declare module 'react' {
  interface CSSProperties {
    [key: string]: string | number | undefined | null
  }
}
