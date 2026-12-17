/** Tipos de la conversación que usan todas las capas. */

export type ChatRole = "user" | "assistant";

export type ChatMessage = {
  role: ChatRole;
  content: string;
};

export type ChatFlow = {
  intent: "recommend" | "modify" | "delete" | "adapt";
  /**
   * "confirm": botones. "form": formulario. "popup": sí o no. "text": escrito.
   * "review": Sí o No al primer cambio de `changes`.
   * "offer": Sí o No a dejar fijo el ajuste.
   */
  step: "confirm" | "form" | "text" | "popup" | "review" | "offer";
  day?: string;
  days?: string[];
  changes?: RoutineChange[];
};

export type RoutineChange = {
  tool: string;
  arguments: Record<string, unknown>;
};

export type ChatReply = ChatMessage & { flow?: ChatFlow };
