/// <reference types="vite/client" />

declare module "*.css";

interface ImportMetaEnv {
  readonly VITE_QUOTATIONS_APP_URL?: string;
}
