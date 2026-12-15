import { CHAT_CONSENT_TEXT_VERSION } from "./legalCopy";

export type ChatConsentRecord = {
  grantedAt: string;
  textVersion: string;
  withdrawnAt?: string | null;
};

export function isConsentRecordActive(
  record: ChatConsentRecord | null | undefined,
  expectedVersion: string = CHAT_CONSENT_TEXT_VERSION,
): boolean {
  if (!record?.grantedAt?.trim()) {
    return false;
  }
  if (record.withdrawnAt?.trim()) {
    return false;
  }
  return record.textVersion === expectedVersion;
}

export function canSendChatMessage(consentActive: boolean): boolean {
  return consentActive;
}