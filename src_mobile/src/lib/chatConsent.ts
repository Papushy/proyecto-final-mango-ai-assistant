import { load } from "@tauri-apps/plugin-store";
import {
  type ChatConsentRecord,
  isConsentRecordActive,
} from "./chatConsentGate";
import { CHAT_CONSENT_TEXT_VERSION } from "./legalCopy";

const STORE_FILE = "settings.json";
const CONSENT_GRANTED_AT_KEY = "chat_consent_granted_at";
const CONSENT_TEXT_VERSION_KEY = "chat_consent_text_version";

let storePromise: ReturnType<typeof load> | null = null;

async function settingsStore() {
  if (!storePromise) {
    storePromise = load(STORE_FILE, { autoSave: true });
  }
  return storePromise;
}

export async function readChatConsent(): Promise<ChatConsentRecord | null> {
  const store = await settingsStore();
  const grantedAt = await store.get<string>(CONSENT_GRANTED_AT_KEY);
  const textVersion = await store.get<string>(CONSENT_TEXT_VERSION_KEY);
  if (typeof grantedAt !== "string" || typeof textVersion !== "string") {
    return null;
  }
  return { grantedAt, textVersion };
}

export async function hasChatConsent(): Promise<boolean> {
  const record = await readChatConsent();
  return isConsentRecordActive(record);
}

export async function grantChatConsent(
  grantedAt: string = new Date().toISOString(),
): Promise<ChatConsentRecord> {
  const record: ChatConsentRecord = {
    grantedAt,
    textVersion: CHAT_CONSENT_TEXT_VERSION,
  };
  const store = await settingsStore();
  await store.set(CONSENT_GRANTED_AT_KEY, record.grantedAt);
  await store.set(CONSENT_TEXT_VERSION_KEY, record.textVersion);
  await store.save();
  return record;
}

export async function withdrawChatConsent(): Promise<void> {
  const store = await settingsStore();
  await store.delete(CONSENT_GRANTED_AT_KEY);
  await store.delete(CONSENT_TEXT_VERSION_KEY);
  await store.save();
}