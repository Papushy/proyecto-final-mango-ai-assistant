import {
  AI_SYSTEM_LABEL,
  DATA_SUBJECT_SUMMARY,
  DEFAULT_DPIA_DOCUMENT_URL,
  MEDICAL_DISCLAIMER,
} from "../lib/legalCopy";

type ChatLegalNoticesProps = {
  dpiaUrl?: string;
};

export function ChatLegalNotices({
  dpiaUrl = DEFAULT_DPIA_DOCUMENT_URL,
}: ChatLegalNoticesProps) {
  return (
    <div className="chat-legal" role="region" aria-label="Avisos legales y de seguridad">
      <p className="chat-legal__badge">{AI_SYSTEM_LABEL}</p>
      <p className="chat-legal__text">{MEDICAL_DISCLAIMER}</p>
      <p className="chat-legal__text">{DATA_SUBJECT_SUMMARY}</p>
      <p className="chat-legal__link-line">
        Información completa:{" "}
        <a className="chat-legal__link" href={dpiaUrl} target="_blank" rel="noreferrer">
          evaluación de impacto (DPIA)
        </a>
        .
      </p>
    </div>
  );
}