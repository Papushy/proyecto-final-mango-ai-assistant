import { FormEvent, useEffect, useRef, useState } from "react";
import {
  DEFAULT_SERVER_BASE_URL,
  getServerBaseUrl,
  setServerBaseUrl,
} from "../lib/serverConfig";

type ServerUrlPanelProps = {
  onSaved?: (url: string) => void;
};

export function ServerUrlPanel({ onSaved }: ServerUrlPanelProps) {
  const [draft, setDraft] = useState(DEFAULT_SERVER_BASE_URL);
  const [saved, setSaved] = useState(DEFAULT_SERVER_BASE_URL);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const onSavedRef = useRef(onSaved);
  onSavedRef.current = onSaved;

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const url = await getServerBaseUrl();
        if (!cancelled) {
          setDraft(url);
          setSaved(url);
          onSavedRef.current?.(url);
        }
      } catch {
        if (!cancelled) {
          setError("No se pudo leer la configuración guardada.");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setStatus(null);
    try {
      await setServerBaseUrl(draft);
      const url = await getServerBaseUrl();
      setSaved(url);
      setDraft(url);
      setStatus("URL guardada.");
      onSaved?.(url);
    } catch {
      setError("Introduce una URL válida (por ejemplo http://127.0.0.1:8000).");
    }
  }

  return (
    <section className="settings-panel" aria-labelledby="server-url-heading">
      <h2 id="server-url-heading">Servidor</h2>
      <p className="settings-panel__hint">
        URL base del backend Mango. Valor actual:{" "}
        <span className="settings-panel__current">{saved}</span>
      </p>
      <form className="settings-form" onSubmit={handleSubmit}>
        <label className="settings-form__label" htmlFor="server-url">
          URL base
        </label>
        <input
          id="server-url"
          className="settings-form__input"
          type="url"
          inputMode="url"
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck={false}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={DEFAULT_SERVER_BASE_URL}
        />
        <button type="submit" className="button button--primary">
          Guardar
        </button>
      </form>
      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}
      {status ? <p className="form-message form-message--ok">{status}</p> : null}
    </section>
  );
}