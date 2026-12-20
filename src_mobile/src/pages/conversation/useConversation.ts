import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ApiError, formatApiError } from "../../api/apiError";
import { sendChangeDecision, sendChatMessage } from "../../api/chatClient";
import {
  isConversationLimitError,
  type ChatRequestError,
} from "../../api/chatError";
import { deleteRoutine } from "../../api/routinesClient";
import { isBeginner } from "../../lib/beginnerSetting";
import { canSendChatMessage } from "../../lib/chatConsentGate";
import { deletionResult, exitFlow, isInputLocked } from "../../lib/chatFlow";
import { getServerBaseUrl } from "../../lib/serverConfig";
import type { ChatFlow, ChatMessage } from "../../shared/chat";
import { useRecommendation } from "./useRecommendation";

type ConversationOptions = {
  serverBaseUrl?: string;
  setError: (error: string | null) => void;
  consentActive: boolean;
  telemetry: boolean;
  onRoutinesChanged: () => void;
};

/** El hilo de la conversación y el flujo abierto. */
export function useConversation({
  serverBaseUrl,
  setError,
  consentActive,
  telemetry,
  onRoutinesChanged,
}: ConversationOptions) {
  const [baseUrl, setBaseUrl] = useState(serverBaseUrl ?? "");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [sendBusy, setSendBusy] = useState(false);
  const [conversationLimitHit, setConversationLimitHit] = useState(false);
  const [flow, setFlow] = useState<ChatFlow | null>(null);
  const recommendation = useRecommendation({
    messages,
    setMessages,
    setFlow,
    setError,
    setSendBusy,
    consentActive,
    telemetry,
    onRoutinesChanged,
  });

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

  useEffect(() => {
    void refreshBaseUrl();
  }, [refreshBaseUrl]);

  function handleNewConversation() {
    setMessages([]);
    setDraft("");
    setError(null);
    setConversationLimitHit(false);
    closeFlow();
  }

  function closeFlow() {
    setFlow(null);
    recommendation.resetProposal();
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
      // El servidor puede haber guardado o cambiado una rutina al responder.
      onRoutinesChanged();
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
      onRoutinesChanged();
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
      onRoutinesChanged();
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

  return {
    messages,
    draft,
    setDraft,
    sendBusy,
    conversationLimitHit,
    flow,
    recommendation,
    handleNewConversation,
    handleExitFlow,
    closeDeletion,
    handleConfirmDeletion,
    handleContinueFlow,
    handleDecision,
    handleSend,
  };
}
