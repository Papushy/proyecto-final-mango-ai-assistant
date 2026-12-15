import { FormEvent, useState } from "react";
import { CONSENT_CHECKBOX_LABEL } from "../lib/legalCopy";

type ChatConsentPanelProps = {
  onGrant: () => Promise<void> | void;
  busy?: boolean;
};

export function ChatConsentPanel({ onGrant, busy = false }: ChatConsentPanelProps) {
  const [checked, setChecked] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (!checked) {
      setError("Marca la casilla para dar tu consentimiento antes del primer mensaje.");
      return;
    }
    try {
      await onGrant();
    } catch {
      setError("No se pudo guardar el consentimiento en el dispositivo.");
    }
  }

  return (
    <section className="chat-consent" aria-labelledby="chat-consent-heading">
      <h2 id="chat-consent-heading">Consentimiento para la conversación</h2>
      <p className="chat-consent__hint">
        Sin tu consentimiento explícito no se enviará ningún mensaje al servidor.
      </p>
      <form className="chat-consent__form" onSubmit={handleSubmit}>
        <label className="chat-consent__checkbox">
          <input
            type="checkbox"
            checked={checked}
            onChange={(e) => setChecked(e.target.checked)}
          />
          <span>{CONSENT_CHECKBOX_LABEL}</span>
        </label>
        <button
          type="submit"
          className="button button--primary"
          disabled={busy || !checked}
        >
          Acepto y quiero chatear
        </button>
      </form>
      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}
    </section>
  );
}