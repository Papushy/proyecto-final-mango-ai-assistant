import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { ApiError, formatApiError } from "../api/apiError";
import {
  isConversationLimitError,
  sendChangeDecision,
  requestRecommendation,
  sendChatMessage,
  type ChatFlow,
  type ChatMessage,
  type ChatRequestError,
} from "../api/chatClient";
import {
  deleteRoutine,
  saveRoutine,
  type Routine,
} from "../api/routinesClient";
import { ChatConsentPanel } from "../components/ChatConsentPanel";
import { ChatFlowPanel } from "../components/ChatFlowPanel";
import { ChatLegalNotices } from "../components/ChatLegalNotices";
import { DeleteRoutinePopup } from "../components/DeleteRoutinePopup";
import { ExerciseSummary } from "../components/ExerciseSummary";
import {
  RecommendationActions,
  RecommendationFormPanel,
} from "../components/RecommendationPanel";
import {
  canSendChatMessage,
  isConsentRecordActive,
} from "../lib/chatConsentGate";
import {
  grantChatConsent,
  hasChatConsent,
  withdrawChatConsent,
} from "../lib/chatConsent";
import { deletionResult, exitFlow, isInputLocked } from "../lib/chatFlow";
import {
  DISCARDED_MESSAGE,
  savedMessage,
  type RecommendationForm,
} from "../lib/recommendation";
import {
  contradictsBeginner,
  isBeginner,
  setBeginner,
} from "../lib/beginnerSetting";
import {
  TELEMETRY_CONSENT_HINT,
  TELEMETRY_CONSENT_LABEL,
} from "../lib/legalCopy";
import {
  hasTelemetryConsent,
  setTelemetryConsent,
} from "../lib/telemetryConsent";
import { getServerBaseUrl } from "../lib/serverConfig";
import { weekdayLabel } from "../lib/weekdays";

type ConversationPageProps = {
  serverBaseUrl?: string;
  onRoutinesChanged: () => void;
};

type Proposal = { form: RecommendationForm; routine: Routine };

// Bloque del servidor que repite en texto la rutina propuesta.
const PROPOSAL_PREFIX = "Rutina recomendada (todavía no está guardada):";

export function ConversationPage({
  serverBaseUrl,
  onRoutinesChanged,
}: ConversationPageProps) {
  const [baseUrl, setBaseUrl] = useState(serverBaseUrl ?? "");
  const [consentActive, setConsentActive] = useState(false);
  const [consentBusy, setConsentBusy] = useState(true);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [sendBusy, setSendBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversationLimitHit, setConversationLimitHit] = useState(false);
  const [flow, setFlow] = useState<ChatFlow | null>(null);
  // Formulario a la espera de que se responda sobre el ajuste de principiante.
  const [levelQuestion, setLevelQuestion] =
    useState<RecommendationForm | null>(null);
  // Rutina recomendada a la espera de Sí, No u otra. Solo en memoria.
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [replacing, setReplacing] = useState(false);

  const threadEnd = useRef<HTMLDivElement>(null);
  // Métricas de uso: desactivadas hasta que la persona las active.
  const [telemetry, setTelemetry] = useState(false);
  // Rutina de cada respuesta que la propuso, para dibujarla igual después.
  const shownRoutines = useRef(new Map<string, Routine>());

  useEffect(() => {
    if (!messages.length) {
      return;
    }
    const routine = [...document.querySelectorAll(".proposal")].pop();
    if (proposal && routine) {
      routine.scrollIntoView({ block: "start" });
    } else {
      threadEnd.current?.scrollIntoView({ block: "end" });
    }
  }, [messages, flow, proposal]);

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

  function handleNewConversation() {
    setMessages([]);
    setDraft("");
    setError(null);
    setConversationLimitHit(false);
    closeFlow();
  }

  function closeFlow() {
    setFlow(null);
    setProposal(null);
    setReplacing(false);
  }

  function handleExitFlow() {
    closeFlow();
    setError(null);
    setMessages(exitFlow);
  }

  function closeDeletion(day: string, deleted: boolean) {
    closeFlow();
    setError(null);
    setMessages((current) => [...current, deletionResult(day, deleted)]);
  }

  async function handleConfirmDeletion(day: string) {
    setError(null);
    setSendBusy(true);
    try {
      await deleteRoutine(day);
      closeDeletion(day, true);
      onRoutinesChanged();
    } catch (caught) {
      // Un 404 es que ya no estaba: también queda eliminada.
      if (caught instanceof ApiError && caught.status === 404) {
        closeDeletion(day, true);
        onRoutinesChanged();
      } else {
        setError(formatApiError(caught));
      }
    } finally {
      setSendBusy(false);
    }
  }

  function finishRecommendation(content: string) {
    closeFlow();
    setError(null);
    setMessages((current) => [...current, { role: "assistant", content }]);
  }

  async function handleRecommend(
    form: RecommendationForm,
    previous: string[] = [],
  ) {
    if (!canSendChatMessage(consentActive)) {
      setError("Debes dar tu consentimiento antes de enviar mensajes.");
      return;
    }
    setError(null);
    setSendBusy(true);
    try {
      // La respuesta sustituye al formulario o a la recomendación anterior.
      const history = messages.slice(0, -1);
      const reply = await requestRecommendation(
        await getServerBaseUrl(),
        history,
        form,
        previous,
        fetch,
        undefined,
        telemetry,
        await isBeginner(),
      );
      // Sin rutina sigue el formulario, con el motivo como texto.
      setMessages([...history, { role: "assistant", content: reply.content }]);
      if (reply.routine) {
        shownRoutines.current.set(reply.content, reply.routine);
      }
      setProposal(reply.routine ? { form, routine: reply.routine } : null);
    } catch (caught) {
      const chatError = caught as ChatRequestError;
      setError(chatError.userMessage ?? "No se pudo recomendar la rutina.");
    } finally {
      setSendBusy(false);
    }
  }

  async function handleSubmitForm(form: RecommendationForm) {
    try {
      if (contradictsBeginner(await isBeginner(), form.level)) {
        setLevelQuestion(form);
        return;
      }
    } catch {
      setError("No se pudo leer tu nivel.");
      return;
    }
    await handleRecommend(form);
  }

  async function answerLevelQuestion(disable: boolean) {
    const form = levelQuestion;
    setLevelQuestion(null);
    if (!form) {
      return;
    }
    if (disable) {
      try {
        await setBeginner(false);
      } catch {
        setError("No se pudo guardar tu nivel.");
        return;
      }
    }
    await handleRecommend(form);
  }

  async function handleSaveProposal(replace: boolean) {
    if (!proposal) {
      return;
    }
    const { weekday, name, exercises } = proposal.routine;
    setError(null);
    setSendBusy(true);
    try {
      await saveRoutine(weekday, { name, exercises }, replace);
      finishRecommendation(savedMessage(name, weekday));
      onRoutinesChanged();
    } catch (caught) {
      if (!replace && caught instanceof ApiError && caught.status === 409) {
        setReplacing(true);
      } else {
        setError(formatApiError(caught));
      }
    } finally {
      setSendBusy(false);
    }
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
        telemetry,
        await isBeginner(),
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
        fetch,
        undefined,
        telemetry,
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
        telemetry,
        await isBeginner(),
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
  // El formulario ocupa el sitio del mensaje que pide los datos.
  const formOpen = flow?.step === "form" && !proposal;
  const visibleMessages = formOpen ? messages.slice(0, -1) : messages;
  const sendDisabled =
    sendBusy ||
    !consentActive ||
    !draft.trim() ||
    conversationLimitHit ||
    inputLocked;

  // La propuesta se muestra como lista; los avisos del mensaje se conservan.
  function renderContent(content: string) {
    const blocks = content.split("\n\n");
    const routine = shownRoutines.current.get(content);
    if (
      !routine ||
      !blocks.some((block) => block.startsWith(PROPOSAL_PREFIX))
    ) {
      return <p className="message__text">{content}</p>;
    }
    const { name, weekday, exercises } = routine;
    const pending = proposal?.routine === routine;
    return blocks.map((block, index) =>
      block.startsWith(PROPOSAL_PREFIX) ? (
        <div key={index} className="proposal">
          <h2 className="proposal__name">{name}</h2>
          <p className="support">
            {weekdayLabel(weekday)}
            {pending ? ", todavía sin guardar" : ""}
          </p>
          <ul className="rows">
            {exercises.map((exercise) => (
              <li key={exercise.name} className="row">
                <ExerciseSummary exercise={exercise} />
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p key={index} className="message__text">
          {block}
        </p>
      ),
    );
  }

  return (
    <section className="screen conversation-screen" aria-labelledby="conversation-heading">
      <header className="screen-header">
        <h1 id="conversation-heading">Conversación</h1>
      </header>

      <ChatLegalNotices>
        <label className="chat-consent__checkbox">
          <input
            type="checkbox"
            checked={telemetry}
            onChange={(e) => void handleTelemetry(e.target.checked)}
          />
          <span>{TELEMETRY_CONSENT_LABEL}</span>
        </label>
        <p className="support">{TELEMETRY_CONSENT_HINT}</p>
        {consentActive && !consentBusy ? (
          <>
            <p className="support">Consentimiento activo para esta conversación.</p>
            <button
              type="button"
              className="button button--text button--danger"
              onClick={() => void handleWithdrawConsent()}
            >
              Retirar consentimiento
            </button>
          </>
        ) : null}
      </ChatLegalNotices>

      {consentBusy ? (
        <p className="support">Cargando preferencias…</p>
      ) : consentActive ? null : (
        <ChatConsentPanel onGrant={handleGrantConsent} busy={consentBusy} />
      )}

      <div className="chat-thread" role="log" aria-live="polite" aria-relevant="additions">
        {messages.length === 0 ? (
          <p className={consentActive ? "chat-thread__empty" : "support"}>
            {consentActive
              ? "Escribe tu primer mensaje cuando quieras."
              : "Los mensajes se habilitan tras el consentimiento."}
          </p>
        ) : (
          <ul className="chat-thread__list">
            {visibleMessages.map((message, index) => (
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

      {flow?.step === "popup" && flow.day ? (
        <DeleteRoutinePopup
          // La pregunta es el último mensaje del asistente.
          question={messages[messages.length - 1]?.content ?? ""}
          busy={sendBusy}
          error={error}
          onConfirm={() => void handleConfirmDeletion(flow.day!)}
          onCancel={() => closeDeletion(flow.day!, false)}
        />
      ) : formOpen ? (
        <RecommendationFormPanel
          intro={messages[messages.length - 1]?.content ?? ""}
          day={flow.day}
          busy={sendBusy || !consentActive}
          onSubmit={(form) => void handleSubmitForm(form)}
          onExit={handleExitFlow}
        />
      ) : proposal ? (
        <RecommendationActions
          replaceDay={replacing ? proposal.routine.weekday : null}
          busy={sendBusy}
          retryDisabled={!consentActive}
          onSave={(replace) => void handleSaveProposal(replace)}
          onDiscard={() => finishRecommendation(DISCARDED_MESSAGE)}
          onRetry={() =>
            void handleRecommend(
              proposal.form,
              proposal.routine.exercises.map((exercise) => exercise.name),
            )
          }
          onKeep={() => setReplacing(false)}
        />
      ) : flow ? (
        <ChatFlowPanel
          key={messages.length}
          flow={flow}
          busy={sendBusy || !consentActive || conversationLimitHit}
          onContinue={(day) => void handleContinueFlow(day)}
          onDecide={(accept) => void handleDecision(accept)}
          onExit={handleExitFlow}
        />
      ) : null}

      {levelQuestion ? (
        <DeleteRoutinePopup
          question="Tienes puesto que eres principiante. ¿Quieres desactivarlo?"
          confirmLabel="Sí"
          cancelLabel="No"
          destructive={false}
          busy={false}
          error={null}
          onConfirm={() => void answerLevelQuestion(true)}
          onCancel={() => void answerLevelQuestion(false)}
        />
      ) : null}

      <div ref={threadEnd} className="chat-thread__end" />

      <div className="chat-dock">
        {error ? (
          <p className="form-message form-message--error" role="alert">
            {error}
          </p>
        ) : null}
        {conversationLimitHit ? (
          <button
            type="button"
            className="button button--primary"
            onClick={handleNewConversation}
          >
            Nueva conversación
          </button>
        ) : null}
        {consentActive && !inputLocked ? (
        <form className="chat-composer" onSubmit={(e) => void handleSend(e)}>
          <label className="visually-hidden" htmlFor="chat-input">
            Mensaje
          </label>
          <textarea
            id="chat-input"
            className="chat-composer__input"
            rows={1}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Escribe tu mensaje…"
            disabled={sendBusy || conversationLimitHit}
          />
          <button
            type="submit"
            className="button button--text"
            disabled={sendDisabled}
          >
            {sendBusy ? "Enviando…" : "Enviar"}
          </button>
        </form>
        ) : null}
      </div>
    </section>
  );
}