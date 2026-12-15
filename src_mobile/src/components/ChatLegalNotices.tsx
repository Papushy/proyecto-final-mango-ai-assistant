import {
  AI_SYSTEM_LABEL,
  DATA_SUBJECT_SUMMARY,
  DPIA_LOCAL_HINT,
  MEDICAL_DISCLAIMER,
} from "../lib/legalCopy";

export function ChatLegalNotices() {
  return (
    <div className="chat-legal" role="region" aria-label="Avisos legales y de seguridad">
      <p className="chat-legal__badge">{AI_SYSTEM_LABEL}</p>
      <p className="chat-legal__text">{MEDICAL_DISCLAIMER}</p>
      <p className="chat-legal__text">{DATA_SUBJECT_SUMMARY}</p>
      <p className="chat-legal__text">{DPIA_LOCAL_HINT}</p>
    </div>
  );
}