import { describe, expect, it } from "vitest";
import {
  canSendChatMessage,
  isConsentRecordActive,
  type ChatConsentRecord,
} from "./chatConsentGate";
import { CHAT_CONSENT_TEXT_VERSION } from "./legalCopy";

describe("isConsentRecordActive", () => {
  it("rechaza ausencia de registro", () => {
    expect(isConsentRecordActive(null)).toBe(false);
    expect(isConsentRecordActive(undefined)).toBe(false);
  });

  it("rechaza versión distinta del texto mostrado", () => {
    const record: ChatConsentRecord = {
      grantedAt: "2026-12-15T10:00:00.000Z",
      textVersion: "otra-version",
    };
    expect(isConsentRecordActive(record, CHAT_CONSENT_TEXT_VERSION)).toBe(false);
  });

  it("acepta registro vigente con versión actual", () => {
    const record: ChatConsentRecord = {
      grantedAt: "2026-12-15T10:00:00.000Z",
      textVersion: CHAT_CONSENT_TEXT_VERSION,
    };
    expect(isConsentRecordActive(record)).toBe(true);
  });

  it("rechaza registro con retirada anotada", () => {
    const record: ChatConsentRecord = {
      grantedAt: "2026-12-15T10:00:00.000Z",
      textVersion: CHAT_CONSENT_TEXT_VERSION,
      withdrawnAt: "2026-12-15T11:00:00.000Z",
    };
    expect(isConsentRecordActive(record)).toBe(false);
  });
});

describe("canSendChatMessage", () => {
  it("bloquea el envío sin consentimiento activo", () => {
    expect(canSendChatMessage(false)).toBe(false);
  });

  it("permite el envío con consentimiento activo", () => {
    expect(canSendChatMessage(true)).toBe(true);
  });
});