import { describe, expect, it } from "vitest";
import {
  CONVERSATION_LIMIT_CODE,
  chatEndpoint,
  isConversationLimitError,
  userMessageFromChatHttpStatus,
} from "./chatClient";

describe("chatEndpoint", () => {
  it("normaliza la base y añade /chat", () => {
    expect(chatEndpoint("http://127.0.0.1:8000/")).toBe(
      "http://127.0.0.1:8000/chat",
    );
  });
});

describe("userMessageFromChatHttpStatus", () => {
  it("mapea 503 con detalle del servidor", () => {
    const result = userMessageFromChatHttpStatus(503, {
      detail: "Ollama no está en marcha.",
    });
    expect(result.userMessage).toBe("Ollama no está en marcha.");
    expect(result.status).toBe(503);
  });

  it("mapea el límite de conversación", () => {
    const result = userMessageFromChatHttpStatus(422, {
      detail: "Límite alcanzado.",
      code: CONVERSATION_LIMIT_CODE,
    });
    expect(result.code).toBe(CONVERSATION_LIMIT_CODE);
    expect(result.userMessage).toBe("Límite alcanzado.");
    expect(isConversationLimitError(result)).toBe(true);
  });

  it("no trata otros 422 como límite de conversación", () => {
    const result = userMessageFromChatHttpStatus(422, { detail: "Vacío." });
    expect(isConversationLimitError(result)).toBe(false);
  });
});