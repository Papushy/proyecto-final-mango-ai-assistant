import { load } from "@tauri-apps/plugin-store";

const STORE_FILE = "settings.json";

let storePromise: ReturnType<typeof load> | null = null;

export function settingsStore() {
  if (!storePromise) {
    storePromise = load(STORE_FILE, { autoSave: true });
  }
  return storePromise;
}
