import type { RecommendationForm } from "../lib/recommendation";
import { normalizeBaseUrl } from "../lib/serverConfig";
import type { Routine } from "./routinesClient";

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

type ChatResponseBody = {
  message?: {
    role?: string;
    content?: string;
  };
  flow?: ChatFlow;
  routine?: Routine | null;
};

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
        "El servidor o el modelo no están disponibles. Comprueba Ollama y el backend Mango.",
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

export function chatEndpoint(baseUrl: string): string {
  return `${normalizeBaseUrl(baseUrl)}/chat`;
}

async function postChat(
  url: string,
  payload: unknown,
  fetchImpl: typeof fetch,
  timeoutMs: number,
): Promise<ChatResponseBody & { content: string }> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetchImpl(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });

    let body: unknown = null;
    const text = await response.text();
    if (text) {
      try {
        body = JSON.parse(text) as unknown;
      } catch {
        body = null;
      }
    }

    if (!response.ok) {
      const error = userMessageFromChatHttpStatus(response.status, body);
      throw error;
    }

    const parsed = body as ChatResponseBody;
    const content = parsed?.message?.content;
    if (typeof content !== "string" || !content.trim()) {
      throw {
        userMessage: "El servidor respondió sin contenido de asistente.",
      } satisfies ChatRequestError;
    }

    return { ...parsed, content };
  } catch (error) {
    if (error && typeof error === "object" && "userMessage" in error) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw {
        userMessage: "La petición tardó demasiado. Inténtalo de nuevo.",
      } satisfies ChatRequestError;
    }
    throw {
      userMessage:
        "No se pudo conectar con el servidor. Comprueba la URL y que el backend esté en marcha.",
    } satisfies ChatRequestError;
  } finally {
    clearTimeout(timeout);
  }
}

export async function sendChatMessage(
  baseUrl: string,
  messages: ChatMessage[],
  fetchImpl: typeof fetch = fetch,
  timeoutMs = 190_000,
  flow?: Pick<ChatFlow, "intent" | "day">,
  telemetryConsent = false,
  beginner = false,
): Promise<ChatReply> {
  const reply = await postChat(
    chatEndpoint(baseUrl),
    {
      messages,
      flow,
      telemetry_consent: telemetryConsent || undefined,
      beginner: beginner || undefined,
    },
    fetchImpl,
    timeoutMs,
  );
  return {
    role: "assistant",
    content: reply.content,
    flow: reply.flow,
  };
}

/** Responde Sí o No a la pregunta abierta sobre los cambios del flujo. */
export async function sendChangeDecision(
  baseUrl: string,
  flow: ChatFlow,
  accept: boolean,
  fetchImpl: typeof fetch = fetch,
  timeoutMs = 30_000,
  telemetryConsent = false,
): Promise<ChatReply> {
  const { intent, step, day, changes } = flow;
  const reply = await postChat(
    `${chatEndpoint(baseUrl)}/changes`,
    {
      intent,
      step,
      day,
      accept,
      changes,
      telemetry_consent: telemetryConsent || undefined,
    },
    fetchImpl,
    timeoutMs,
  );
  return { role: "assistant", content: reply.content, flow: reply.flow };
}

export async function requestRecommendation(
  baseUrl: string,
  messages: ChatMessage[],
  form: RecommendationForm,
  previous: string[] = [],
  fetchImpl: typeof fetch = fetch,
  timeoutMs = 190_000,
  telemetryConsent = false,
  beginner = false,
): Promise<{ content: string; routine: Routine | null }> {
  const reply = await postChat(
    `${chatEndpoint(baseUrl)}/recommendation`,
    {
      ...form,
      messages,
      previous,
      telemetry_consent: telemetryConsent || undefined,
      beginner: beginner || undefined,
    },
    fetchImpl,
    timeoutMs,
  );
  return {
    content: reply.content,
    routine: reply.routine ?? null,
  };
}
