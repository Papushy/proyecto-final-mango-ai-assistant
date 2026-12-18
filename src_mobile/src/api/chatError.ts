export const CONVERSATION_LIMIT_CODE = "conversation_limit";

export type ChatRequestError = {
  userMessage: string;
  code?: string;
  status?: number;
};

export function isConversationLimitError(
  error: Pick<ChatRequestError, "code"> | null | undefined,
): boolean {
  return error?.code === CONVERSATION_LIMIT_CODE;
}

function detailFromBody(body: unknown): string | undefined {
  if (!body || typeof body !== "object") {
    return undefined;
  }
  const detail = (body as { detail?: unknown }).detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0];
    if (first && typeof first === "object" && "msg" in first) {
      const msg = (first as { msg?: unknown }).msg;
      if (typeof msg === "string") {
        return msg;
      }
    }
  }
  return undefined;
}

function codeFromBody(body: unknown): string | undefined {
  if (!body || typeof body !== "object") {
    return undefined;
  }
  const code = (body as { code?: unknown }).code;
  return typeof code === "string" ? code : undefined;
}

export function userMessageFromChatHttpStatus(
  status: number,
  body: unknown,
): ChatRequestError {
  const detail = detailFromBody(body);
  const code = codeFromBody(body);

  if (status === 503) {
    return {
      status,
      code,
      userMessage:
        detail ??
        "El servidor o el modelo no están disponibles. Comprueba el backend Mango y tu conexión a internet.",
    };
  }

  if (status === 422 && code === CONVERSATION_LIMIT_CODE) {
    return {
      status,
      code,
      userMessage:
        detail ??
        "La conversación llegó al límite de mensajes. Empieza una conversación nueva.",
    };
  }

  if (status === 422) {
    return {
      status,
      code,
      userMessage: detail ?? "No se pudo enviar el mensaje. Revisa el texto e inténtalo de nuevo.",
    };
  }

  if (status === 504) {
    return {
      status,
      code,
      userMessage: detail ?? "El modelo ha tardado demasiado. Inténtalo de nuevo.",
    };
  }

  if (status >= 500) {
    return {
      status,
      code,
      userMessage: "Error en el servidor. Inténtalo de nuevo más tarde.",
    };
  }

  return {
    status,
    code,
    userMessage: detail ?? "No se pudo completar la petición de chat.",
  };
}
