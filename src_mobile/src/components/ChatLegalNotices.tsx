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
      <p className="chat-legal__badge">{AI_SYSTEM_LABEL}</p>
      <p className="chat-legal__text">{MEDICAL_DISCLAIMER}</p>
      <p className="chat-legal__text">{DATA_SUBJECT_SUMMARY}</p>
      <p className="chat-legal__text">{DPIA_LOCAL_HINT}</p>
      <p className="chat-legal__link-line">
        <button type="button" className="chat-legal__link" onClick={() => void openDpia()}>
          {DPIA_OPEN_LABEL}
        </button>
      </p>
      {dpiaOpen ? (
        <div className="chat-legal__dialog" role="dialog" aria-modal="true" aria-labelledby={titleId}>
          <h2 id={titleId} className="chat-legal__dialog-title">
            {DPIA_OPEN_LABEL}
          </h2>
          {dpiaError ? (
            <p className="chat-legal__text">{dpiaError}</p>
          ) : (
            <pre className="chat-legal__dialog-body">{dpiaText ?? "Cargando…"}</pre>
          )}
          <button
            type="button"
            className="button button--primary chat-legal__dialog-close"
            onClick={() => setDpiaOpen(false)}
          >
            {DPIA_CLOSE_LABEL}
          </button>
        </div>
      ) : null}
    </div>
  );
}
