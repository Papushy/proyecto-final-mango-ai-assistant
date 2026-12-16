import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  isConversationLimitError,
  sendChangeDecision,
  sendChatMessage,
  type ChatFlow,
  type ChatMessage,
  type ChatRequestError,
} from "../api/chatClient";
import { ChatConsentPanel } from "../components/ChatConsentPanel";
import { ChatFlowPanel } from "../components/ChatFlowPanel";
import { ChatLegalNotices } from "../components/ChatLegalNotices";
import {
  canSendChatMessage,
  isConsentRecordActive,
} from "../lib/chatConsentGate";
import {
  grantChatConsent,
  hasChatConsent,
  withdrawChatConsent,
} from "../lib/chatConsent";
import { exitFlow, isInputLocked } from "../lib/chatFlow";
import { getServerBaseUrl } from "../lib/serverConfig";

type ConversationPageProps = {
  serverBaseUrl?: string;
};

export function ConversationPage({ serverBaseUrl }: ConversationPageProps) {
  const [baseUrl, setBaseUrl] = useState(serverBaseUrl ?? "");
  const [consentActive, setConsentActive] = useState(false);
  const [consentBusy, setConsentBusy] = useState(true);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [sendBusy, setSendBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversationLimitHit, setConversationLimitHit] = useState(false);
  const [flow, setFlow] = useState<ChatFlow | null>(null);

  const refreshBaseUrl = useCallback(async () => {
    try {
      const stored = await getServerBaseUrl();
      setBaseUrl(serverBaseUrl ?? stored);
    } catch {
      if (serverBaseUrl) {
        setBaseUrl(serverBaseUrl);
        return;
      }
      setError("No se pudo leer la URL del servidor.");
    }
  }, [serverBaseUrl]);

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
    void refreshBaseUrl();
  }, [refreshBaseUrl]);

  useEffect(() => {
    void refreshConsent();
  }, [refreshConsent]);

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

  function handleNewConversation() {
    setMessages([]);
    setDraft("");
    setError(null);
    setConversationLimitHit(false);
    setFlow(null);
  }

  function handleExitFlow() {
    setFlow(null);
    setError(null);
    setMessages(exitFlow);
  }

  async function handleContinueFlow(day: string) {
    if (!flow) {
      return;
    }
    if (!canSendChatMessage(consentActive)) {
      setError("Debes dar tu consentimiento antes de enviar mensajes.");
      return;
    }
    setError(null);
    setSendBusy(true);
    try {
      // El último mensaje es el aviso que abrió el flujo: se sustituye.
      const history = messages.slice(0, -1);
      const reply = await sendChatMessage(
        await getServerBaseUrl(),
        history,
        fetch,
        undefined,
        { intent: flow.intent, day: day || flow.day },
      );
      setMessages([...history, { role: reply.role, content: reply.content }]);
      setFlow(reply.flow ?? null);
    } catch (caught) {
      const chatError = caught as ChatRequestError;
      setError(chatError.userMessage ?? "No se pudo continuar.");
      setConversationLimitHit(isConversationLimitError(chatError));
    } finally {
      setSendBusy(false);
    }
  }

  async function handleDecision(accept: boolean) {
    if (!flow) {
      return;
    }
    setError(null);
    setSendBusy(true);
    try {
      const reply = await sendChangeDecision(
        await getServerBaseUrl(),
        flow,
        accept,
      );
      setMessages((current) => [
        ...current,
        { role: "user", content: accept ? "Sí" : "No" },
        { role: reply.role, content: reply.content },
      ]);
      setFlow(reply.flow ?? null);
    } catch (caught) {
      const chatError = caught as ChatRequestError;
      setError(chatError.userMessage ?? "No se pudo responder.");
    } finally {
      setSendBusy(false);
    }
  }

  async function handleSend(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setConversationLimitHit(false);
    const text = draft.trim();
    if (!text || isInputLocked(flow)) {
      return;
    }
    if (!canSendChatMessage(consentActive)) {
      setError("Debes dar tu consentimiento antes de enviar mensajes.");
      return;
    }

    let resolvedBaseUrl = baseUrl;
    try {
      resolvedBaseUrl = await getServerBaseUrl();
      setBaseUrl(resolvedBaseUrl);
    } catch {
      if (!resolvedBaseUrl) {
        setError("Configura la URL del servidor antes de chatear.");
        return;
      }
    }
    if (!resolvedBaseUrl) {
      setError("Configura la URL del servidor antes de chatear.");
      return;
    }

    const nextMessages: ChatMessage[] = [...messages, { role: "user", content: text }];
    setDraft("");
    setMessages(nextMessages);
    setSendBusy(true);
    try {
      const reply = await sendChatMessage(
        resolvedBaseUrl,
        nextMessages,
        fetch,
        undefined,
        flow ? { intent: flow.intent, day: flow.day } : undefined,
      );
      setMessages((current) => [
        ...current,
        { role: reply.role, content: reply.content },
      ]);
      setFlow(reply.flow ?? null);
    } catch (caught) {
      const chatError = caught as ChatRequestError;
      setError(chatError.userMessage ?? "No se pudo enviar el mensaje.");
      setConversationLimitHit(isConversationLimitError(chatError));
      setMessages((current) => current.slice(0, -1));
      setDraft(text);
    } finally {
      setSendBusy(false);
    }
  }

  const inputLocked = isInputLocked(flow);
  const sendDisabled =
    sendBusy ||
    !consentActive ||
    !draft.trim() ||
    conversationLimitHit ||
    inputLocked;

  return (
    <section className="screen conversation-screen" aria-labelledby="conversation-heading">
      <header className="screen-header">
        <h1 id="conversation-heading">Conversación</h1>
        <p className="screen-subtitle">
          Habla con el asistente para planificar y adaptar tu entrenamiento.
        </p>
      </header>

      <ChatLegalNotices />

      {consentBusy ? (
        <p className="chat-status">Cargando preferencias…</p>
      ) : consentActive ? (
        <div className="chat-consent-active">
          <p className="chat-status chat-status--ok">Consentimiento activo para esta conversación.</p>
          <button
            type="button"
            className="button button--ghost"
            onClick={() => void handleWithdrawConsent()}
            disabled={consentBusy}
          >
            Retirar consentimiento
          </button>
        </div>
      ) : (
        <ChatConsentPanel onGrant={handleGrantConsent} busy={consentBusy} />
      )}

      <div className="chat-thread" role="log" aria-live="polite" aria-relevant="additions">
        {messages.length === 0 ? (
          <p className="chat-thread__empty">
            {consentActive
              ? "Escribe tu primer mensaje cuando quieras."
              : "Los mensajes se habilitan tras el consentimiento."}
          </p>
        ) : (
          <ul className="chat-thread__list">
            {messages.map((message, index) => (
              <li
                key={`${message.role}-${index}-${message.content.slice(0, 24)}`}
                className={
                  message.role === "user"
                    ? "chat-bubble chat-bubble--user"
                    : "chat-bubble chat-bubble--assistant"
                }
              >
                <span className="chat-bubble__role">
                  {message.role === "user" ? "Tú" : "Asistente"}
                </span>
                <p className="chat-bubble__text">{message.content}</p>
              </li>
            ))}
          </ul>
        )}
      </div>

      {flow ? (
        <ChatFlowPanel
          key={messages.length}
          flow={flow}
          busy={sendBusy || !consentActive || conversationLimitHit}
          onContinue={(day) => void handleContinueFlow(day)}
          onDecide={(accept) => void handleDecision(accept)}
          onExit={handleExitFlow}
        />
      ) : null}

      <form className="chat-composer" onSubmit={(e) => void handleSend(e)}>
        <label className="visually-hidden" htmlFor="chat-input">
          Mensaje
        </label>
        <textarea
          id="chat-input"
          className="chat-composer__input"
          rows={3}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={
            inputLocked
              ? "Usa los botones o sal para volver a escribir."
              : consentActive
              ? "Escribe tu mensaje…"
              : "Da tu consentimiento para escribir…"
          }
          disabled={
            !consentActive || sendBusy || conversationLimitHit || inputLocked
          }
        />
        <button
          type="submit"
          className="button button--primary"
          disabled={sendDisabled}
        >
          {sendBusy ? "Enviando…" : "Enviar"}
        </button>
      </form>

      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}
      {conversationLimitHit ? (
        <div className="chat-limit-recovery">
          <button
            type="button"
            className="button button--primary"
            onClick={handleNewConversation}
          >
            Nueva conversación
          </button>
        </div>
      ) : null}
    </section>
  );
}