import { settingsStore } from "./settingsStore";

// Al cambiar qué se envía o el texto, subir la versión: se vuelve a pedir.
export const TELEMETRY_CONSENT_VERSION = "2026-12-16-agent-events-v1";

const TELEMETRY_CONSENT_KEY = "telemetry_consent_version";

export async function hasTelemetryConsent(): Promise<boolean> {
  const store = await settingsStore();
  return (
    (await store.get<string>(TELEMETRY_CONSENT_KEY)) ===
    TELEMETRY_CONSENT_VERSION
  );
}

export async function setTelemetryConsent(granted: boolean): Promise<void> {
  const store = await settingsStore();
  if (granted) {
    await store.set(TELEMETRY_CONSENT_KEY, TELEMETRY_CONSENT_VERSION);
  } else {
    await store.delete(TELEMETRY_CONSENT_KEY);
  }
  await store.save();
}
