import { useEffect, useRef, useState } from "react";
import { ChatConsentPanel } from "../components/ChatConsentPanel";
import { ChatFlowPanel } from "../components/ChatFlowPanel";
import { ChatLegalNotices } from "../components/ChatLegalNotices";
import { ChatComposer } from "../components/conversation/ChatComposer";
import { ChatThread } from "../components/conversation/ChatThread";
import { ConsentSettings } from "../components/conversation/ConsentSettings";
import { MessageContent } from "../components/conversation/MessageContent";
import { DeleteRoutinePopup } from "../components/DeleteRoutinePopup";
import {
  RecommendationActions,
  RecommendationFormPanel,
} from "../components/RecommendationPanel";
import { isInputLocked } from "../lib/chatFlow";
import { DISCARDED_MESSAGE } from "../lib/recommendation";
import { useChatConsent } from "./conversation/useChatConsent";
import { useConversation } from "./conversation/useConversation";

type ConversationPageProps = {
  serverBaseUrl?: string;
  onRoutinesChanged: () => void;
};

export function ConversationPage({
  serverBaseUrl,
  onRoutinesChanged,
}: ConversationPageProps) {
  const [error, setError] = useState<string | null>(null);
  const consent = useChatConsent(setError);
  const { consentActive, consentBusy } = consent;
  const chat = useConversation({
    serverBaseUrl,
    setError,
    consentActive,
    telemetry: consent.telemetry,
    onRoutinesChanged,
  });
  const { messages, draft, sendBusy, conversationLimitHit, flow, recommendation } =
    chat;
  const { levelQuestion, proposal, replacing } = recommendation;

  const threadEnd = useRef<HTMLDivElement>(null);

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

  function renderContent(content: string) {
    const routine = recommendation.shownRoutines.current.get(content);
    return (
      <MessageContent
        content={content}
        routine={routine}
        pending={proposal?.routine === routine}
      />
    );
  }

  return (
    <section className="screen conversation-screen" aria-labelledby="conversation-heading">
      <header className="screen-header">
        <h1 id="conversation-heading">Conversación</h1>
      </header>

      <ChatLegalNotices>
        <ConsentSettings
          telemetry={consent.telemetry}
          canWithdraw={consentActive && !consentBusy}
          onTelemetry={(granted) => void consent.handleTelemetry(granted)}
          onWithdraw={() => void consent.handleWithdrawConsent()}
        />
      </ChatLegalNotices>

      {consentBusy ? (
        <p className="support">Cargando preferencias…</p>
      ) : consentActive ? null : (
        <ChatConsentPanel onGrant={consent.handleGrantConsent} busy={consentBusy} />
      )}

      <ChatThread
        messages={visibleMessages}
        empty={messages.length === 0}
        consentActive={consentActive}
        renderContent={renderContent}
      />

      {flow?.step === "popup" && flow.day ? (
        <DeleteRoutinePopup
          // La pregunta es el último mensaje del asistente.
          question={messages[messages.length - 1]?.content ?? ""}
          busy={sendBusy}
          error={error}
          onConfirm={() => void chat.handleConfirmDeletion(flow.day!)}
          onCancel={() => chat.closeDeletion(flow.day!, false)}
        />
      ) : formOpen ? (
        <RecommendationFormPanel
          intro={messages[messages.length - 1]?.content ?? ""}
          day={flow.day}
          busy={sendBusy || !consentActive}
          onSubmit={(form) => void recommendation.handleSubmitForm(form)}
          onExit={chat.handleExitFlow}
        />
      ) : proposal ? (
        <RecommendationActions
          replaceDay={replacing ? proposal.routine.weekday : null}
          busy={sendBusy}
          retryDisabled={!consentActive}
          onSave={(replace) => void recommendation.handleSaveProposal(replace)}
          onDiscard={() => recommendation.finishRecommendation(DISCARDED_MESSAGE)}
          onRetry={() =>
            void recommendation.handleRecommend(
              proposal.form,
              proposal.routine.exercises.map((exercise) => exercise.name),
            )
          }
          onKeep={recommendation.keepSaved}
        />
      ) : flow ? (
        <ChatFlowPanel
          key={messages.length}
          flow={flow}
          busy={sendBusy || !consentActive || conversationLimitHit}
          onContinue={(day) => void chat.handleContinueFlow(day)}
          onDecide={(accept) => void chat.handleDecision(accept)}
          onExit={chat.handleExitFlow}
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
          onConfirm={() => void recommendation.answerLevelQuestion(true)}
          onCancel={() => void recommendation.answerLevelQuestion(false)}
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
            onClick={chat.handleNewConversation}
          >
            Nueva conversación
          </button>
        ) : null}
        {consentActive && !inputLocked ? (
          <ChatComposer
            draft={draft}
            sending={sendBusy}
            inputDisabled={sendBusy || conversationLimitHit}
            sendDisabled={sendDisabled}
            onDraft={chat.setDraft}
            onSend={(e) => void chat.handleSend(e)}
          />
        ) : null}
      </div>
    </section>
  );
}
