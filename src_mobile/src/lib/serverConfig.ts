import { load } from "@tauri-apps/plugin-store";

export const DEFAULT_SERVER_BASE_URL = "http://127.0.0.1:8000";
const STORE_FILE = "settings.json";
const SERVER_URL_KEY = "server_base_url";

let storePromise: ReturnType<typeof load> | null = null;

async function settingsStore() {
  if (!storePromise) {
    storePromise = load(STORE_FILE, { autoSave: true });
  }
  return storePromise;
}

export function normalizeBaseUrl(url: string): string {
  return url.trim().replace(/\/+$/, "");
}

export async function getServerBaseUrl(): Promise<string> {
  const store = await settingsStore();
  const stored = await store.get<string>(SERVER_URL_KEY);
  if (typeof stored === "string" && stored.trim()) {
    return normalizeBaseUrl(stored);
  }
  return DEFAULT_SERVER_BASE_URL;
}

export async function setServerBaseUrl(url: string): Promise<void> {
  const normalized = normalizeBaseUrl(url);
  new URL(normalized);
  const store = await settingsStore();
  await store.set(SERVER_URL_KEY, normalized);
  await store.save();
}