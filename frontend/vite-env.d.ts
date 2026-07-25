/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string;
  readonly VITE_DEMO_MODE?: string;
  readonly VITE_JWT_SECRET?: string;
  readonly VITE_DEFAULT_JWT?: string;
  readonly VITE_DEFAULT_USER_ID?: string;
  readonly VITE_JIRA_BASE_URL?: string;
  readonly VITE_GITHUB_REPO?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}