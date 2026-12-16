import { useId, useState } from "react";
import {
  AI_SYSTEM_LABEL,
  DATA_SUBJECT_SUMMARY,
  DPIA_CLOSE_LABEL,
  DPIA_LOCAL_HINT,
  DPIA_OPEN_LABEL,
  MEDICAL_DISCLAIMER,
} from "../lib/legalCopy";
import { loadDpiaDocument } from "../lib/dpiaDocument";

export function ChatLegalNotices() {
  const [dpiaOpen, setDpiaOpen] = useState(false);
  const [dpiaText, setDpiaText] = useState<string | null>(null);
  const [dpiaError, setDpiaError] = useState<string | null>(null);
  const titleId = useId();

  async function openDpia() {
    setDpiaError(null);
    setDpiaOpen(true);
    try {
      setDpiaText(await loadDpiaDocument());
    } catch {
      setDpiaText(null);
      setDpiaError("No se pudo cargar la evaluación de impacto empaquetada en la app.");
    }
  }

  return (
    <div className="chat-legal" role="region" aria-label="Avisos legales y de seguridad">
      <p className="support">
        {AI_SYSTEM_LABEL} {MEDICAL_DISCLAIMER}
      </p>
      <details className="disclosure">
        <summary>Más información</summary>
        <p className="support">{DATA_SUBJECT_SUMMARY}</p>
        <p className="support">{DPIA_LOCAL_HINT}</p>
        <button type="button" className="button button--text" onClick={() => void openDpia()}>
          {DPIA_OPEN_LABEL}
        </button>
      </details>
      {dpiaOpen ? (
        <div className="chat-legal__dialog" role="dialog" aria-modal="true" aria-labelledby={titleId}>
          <h2 id={titleId} className="chat-legal__dialog-title">
            {DPIA_OPEN_LABEL}
          </h2>
          {dpiaError ? (
            <p className="support">{dpiaError}</p>
          ) : (
            <pre className="chat-legal__dialog-body">{dpiaText ?? "Cargando…"}</pre>
          )}
          <button
            type="button"
            className="button button--primary"
            onClick={() => setDpiaOpen(false)}
          >
            {DPIA_CLOSE_LABEL}
          </button>
        </div>
      ) : null}
    </div>
  );
}
