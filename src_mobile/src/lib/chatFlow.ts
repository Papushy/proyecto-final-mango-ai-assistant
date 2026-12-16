import type { ChatFlow, ChatMessage } from "../api/chatClient";
import { weekdayLabel } from "./weekdays";

export const FLOW_TITLES: Record<ChatFlow["intent"], string> = {
  recommend: "Nueva rutina",
  modify: "Modificar rutina",
  delete: "Eliminar rutina",
  adapt: "Adaptar rutina",
};

export const FLOW_EXIT_MESSAGE =
  "Has salido sin continuar. No se ha guardado ningún cambio pendiente.";

/** Con el flujo en botones o en formulario no se puede escribir. */
export function isInputLocked(flow: ChatFlow | null): boolean {
  return (
    flow?.step === "confirm" ||
    flow?.step === "form" ||
    flow?.step === "popup"
  );
}

export function canContinueFlow(flow: ChatFlow, chosenDay: string): boolean {
  return !flow.days?.length || flow.days.includes(chosenDay);
}

/**
 * El aviso de salida queda como último mensaje del asistente: así un «sí»
 * posterior no confirma una propuesta del flujo abandonado.
 */
export function exitFlow(messages: ChatMessage[]): ChatMessage[] {
  return [...messages, { role: "assistant", content: FLOW_EXIT_MESSAGE }];
}

/** Cierra el popup de eliminar dejando el resultado en la conversación. */
export function deletionResult(day: string, deleted: boolean): ChatMessage {
  const routine = `la rutina del ${weekdayLabel(day).toLowerCase()}`;
  return {
    role: "assistant",
    content: deleted
      ? `He eliminado ${routine}.`
      : `No se ha eliminado nada: ${routine} sigue guardada.`,
  };
}
