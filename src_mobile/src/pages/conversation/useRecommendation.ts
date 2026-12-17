import { useRef, useState, type Dispatch, type SetStateAction } from "react";
import { ApiError, formatApiError } from "../../api/apiError";
import { requestRecommendation } from "../../api/chatClient";
import type { ChatRequestError } from "../../api/chatError";
import { saveRoutine } from "../../api/routinesClient";
import {
  contradictsBeginner,
  isBeginner,
  setBeginner,
} from "../../lib/beginnerSetting";
import { canSendChatMessage } from "../../lib/chatConsentGate";
import {
  savedMessage,
  type RecommendationForm,
} from "../../lib/recommendation";
import { getServerBaseUrl } from "../../lib/serverConfig";
import type { ChatFlow, ChatMessage } from "../../shared/chat";
import type { Routine } from "../../shared/routine";

export type Proposal = { form: RecommendationForm; routine: Routine };

type RecommendationOptions = {
  messages: ChatMessage[];
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>;
  setFlow: (flow: ChatFlow | null) => void;
  setError: (error: string | null) => void;
  setSendBusy: (busy: boolean) => void;
  consentActive: boolean;
  telemetry: boolean;
  onRoutinesChanged: () => void;
};

/** La rutina recomendada: pedirla, guardarla, descartarla o pedir otra. */
export function useRecommendation({
  messages,
  setMessages,
  setFlow,
  setError,
  setSendBusy,
  consentActive,
  telemetry,
  onRoutinesChanged,
}: RecommendationOptions) {
  // Formulario a la espera de que se responda sobre el ajuste de principiante.
  const [levelQuestion, setLevelQuestion] =
    useState<RecommendationForm | null>(null);
  // Rutina recomendada a la espera de Sí, No u otra. Solo en memoria.
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [replacing, setReplacing] = useState(false);
  // Rutina de cada respuesta que la propuso, para dibujarla igual después.
  const shownRoutines = useRef(new Map<string, Routine>());

  function resetProposal() {
    setProposal(null);
    setReplacing(false);
  }

  function finishRecommendation(content: string) {
    setFlow(null);
    resetProposal();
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

  return {
    levelQuestion,
    proposal,
    replacing,
    shownRoutines,
    resetProposal,
    keepSaved: () => setReplacing(false),
    finishRecommendation,
    handleRecommend,
    handleSubmitForm,
    answerLevelQuestion,
    handleSaveProposal,
  };
}
