import type { ChatFlow, ChatMessage } from "../api/chatClient";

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
  return flow?.step === "confirm" || flow?.step === "form";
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
