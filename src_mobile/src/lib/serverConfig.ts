import { settingsStore } from "./settingsStore";

export const DEFAULT_SERVER_BASE_URL = "http://127.0.0.1:8000";
const SERVER_URL_KEY = "server_base_url";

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