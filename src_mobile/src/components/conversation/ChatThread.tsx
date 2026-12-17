import type { ReactNode } from "react";
import type { ChatMessage } from "../../shared/chat";

type ChatThreadProps = {
  messages: ChatMessage[];
  /** Sin ningún mensaje en la conversación, ocultos incluidos. */
  empty: boolean;
  consentActive: boolean;
  renderContent: (content: string) => ReactNode;
};

export function ChatThread({
  messages,
  empty,
  consentActive,
  renderContent,
}: ChatThreadProps) {
  return (
    <div className="chat-thread" role="log" aria-live="polite" aria-relevant="additions">
      {empty ? (
        <p className={consentActive ? "chat-thread__empty" : "support"}>
          {consentActive
            ? "Escribe tu primer mensaje cuando quieras."
            : "Los mensajes se habilitan tras el consentimiento."}
        </p>
      ) : (
        <ul className="chat-thread__list">
          {messages.map((message, index) => (
            <li
              key={`${message.role}-${index}-${message.content.slice(0, 24)}`}
              className={`message message--${message.role}`}
            >
              <span className="visually-hidden">
                {message.role === "user" ? "Tú: " : "Asistente: "}
              </span>
              {renderContent(message.content)}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
