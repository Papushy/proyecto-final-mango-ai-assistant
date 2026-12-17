import type { ChatFlow, ChatMessage, ChatReply } from "../shared/chat";
import type { Routine } from "../shared/routine";
import type { RecommendationForm } from "../lib/recommendation";
import { normalizeBaseUrl } from "../lib/serverConfig";
import { userMessageFromChatHttpStatus, type ChatRequestError } from "./chatError";

type ChatResponseBody = {
  message?: {
    role?: string;
    content?: string;
  };
  flow?: ChatFlow;
  routine?: Routine | null;
};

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
