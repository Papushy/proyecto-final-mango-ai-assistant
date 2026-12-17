import { useCallback, useEffect, useState } from "react";
import {
  grantChatConsent,
  hasChatConsent,
  withdrawChatConsent,
} from "../../lib/chatConsent";
import { isConsentRecordActive } from "../../lib/chatConsentGate";
import {
  hasTelemetryConsent,
  setTelemetryConsent,
} from "../../lib/telemetryConsent";

/** Consentimiento del chat y de las métricas de uso. */
export function useChatConsent(setError: (error: string | null) => void) {
  const [consentActive, setConsentActive] = useState(false);
  const [consentBusy, setConsentBusy] = useState(true);
  // Métricas de uso: desactivadas hasta que la persona las active.
  const [telemetry, setTelemetry] = useState(false);

  const refreshConsent = useCallback(async () => {
    setConsentBusy(true);
    try {
      setConsentActive(await hasChatConsent());
    } catch {
      setConsentActive(false);
      setError("No se pudo leer el estado de consentimiento.");
    } finally {
      setConsentBusy(false);
    }
  }, []);

  useEffect(() => {
    void refreshConsent();
  }, [refreshConsent]);

  useEffect(() => {
    void hasTelemetryConsent()
      .then(setTelemetry)
      .catch(() => setTelemetry(false));
  }, []);

  async function handleTelemetry(granted: boolean) {
    setError(null);
    // Retirar surte efecto aunque falle el guardado.
    setTelemetry(false);
    try {
      await setTelemetryConsent(granted);
      setTelemetry(granted);
    } catch {
      setError("No se pudo guardar la preferencia de métricas.");
    }
  }

  async function handleGrantConsent() {
    setConsentBusy(true);
    setError(null);
    try {
      const record = await grantChatConsent();
      setConsentActive(isConsentRecordActive(record));
    } finally {
      setConsentBusy(false);
    }
  }

  async function handleWithdrawConsent() {
    setConsentBusy(true);
    setError(null);
    try {
      await withdrawChatConsent();
      setConsentActive(false);
    } catch {
      setError("No se pudo retirar el consentimiento.");
    } finally {
      setConsentBusy(false);
    }
  }

  return {
    consentActive,
    consentBusy,
    telemetry,
    handleTelemetry,
    handleGrantConsent,
    handleWithdrawConsent,
  };
}
