import { beforeEach, describe, expect, it, vi } from "vitest";
import { CHAT_CONSENT_TEXT_VERSION } from "./legalCopy";

const storeState = new Map<string, unknown>();

const mockStore = {
  get: vi.fn(async (key: string) => storeState.get(key)),
  set: vi.fn(async (key: string, value: unknown) => {
    storeState.set(key, value);
  }),
  delete: vi.fn(async (key: string) => {
    storeState.delete(key);
  }),
  save: vi.fn(async () => undefined),
};

vi.mock("@tauri-apps/plugin-store", () => ({
  load: vi.fn(async () => mockStore),
}));

describe("chatConsent store", () => {
  beforeEach(() => {
    storeState.clear();
    vi.resetModules();
    mockStore.get.mockClear();
    mockStore.set.mockClear();
    mockStore.delete.mockClear();
    mockStore.save.mockClear();
  });

  it("guarda consentimiento y lo reconoce como activo", async () => {
    const { grantChatConsent, hasChatConsent } = await import("./chatConsent");
    await grantChatConsent("2026-12-15T12:00:00.000Z");
    await expect(hasChatConsent()).resolves.toBe(true);
  });

  it("tras retirar el consentimiento bloquea el envío hasta volver a consentir", async () => {
    const { grantChatConsent, withdrawChatConsent, hasChatConsent } =
      await import("./chatConsent");
    const { canSendChatMessage } = await import("./chatConsentGate");

    await grantChatConsent("2026-12-15T12:00:00.000Z");
    await expect(hasChatConsent()).resolves.toBe(true);
    expect(canSendChatMessage(true)).toBe(true);

    await withdrawChatConsent();
    await expect(hasChatConsent()).resolves.toBe(false);
    expect(canSendChatMessage(false)).toBe(false);
  });

  it("persiste la versión del texto mostrado al conceder", async () => {
    const { grantChatConsent, readChatConsent } = await import("./chatConsent");
    await grantChatConsent("2026-12-15T12:00:00.000Z");
    const record = await readChatConsent();
    expect(record?.textVersion).toBe(CHAT_CONSENT_TEXT_VERSION);
  });
});