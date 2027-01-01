/// <reference types="vite/client" />

declare const __AURA_DEV_MOCK_MODE__: boolean;

interface ImportMetaEnv {
  readonly VITE_USE_MOCK_API?: string;
  readonly VITE_API_BASE_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
