import { describe, expect, it } from "vitest";
import {
  chatEndpoint,
  sendChangeDecision,
  sendChatMessage,
} from "./chatClient";

describe("chatEndpoint", () => {
  it("normaliza la base y añade /chat", () => {
    expect(chatEndpoint("http://127.0.0.1:8000/")).toBe(
      "http://127.0.0.1:8000/chat",
    );
  });
});

describe("sendChangeDecision", () => {
  it("envía la respuesta y los cambios pendientes a /chat/changes", async () => {
    let url = "";
    let sent: unknown;
    const fetchImpl = (async (input: string, init: RequestInit) => {
      url = input;
      sent = JSON.parse(init.body as string);
      return new Response(
        JSON.stringify({ message: { role: "assistant", content: "Hecho" } }),
      );
    }) as unknown as typeof fetch;
    const changes = [{ tool: "delete_exercise", arguments: { position: 1 } }];

    const reply = await sendChangeDecision(
      "http://localhost:8000",
      { intent: "modify", step: "review", day: "lunes", changes },
      false,
      fetchImpl,
    );

    expect(url).toBe("http://localhost:8000/chat/changes");
    expect(sent).toEqual({
      intent: "modify",
      step: "review",
      day: "lunes",
      accept: false,
      changes,
    });
    expect(reply.content).toBe("Hecho");
  });
});

describe("consentimiento de métricas", () => {
  it("solo se envía cuando está activado", async () => {
    const sent: Record<string, unknown>[] = [];
    const fetchImpl = (async (_: string, init: RequestInit) => {
      sent.push(JSON.parse(init.body as string));
      return new Response(
        JSON.stringify({ message: { role: "assistant", content: "Hola" } }),
      );
    }) as unknown as typeof fetch;

    await sendChatMessage("http://localhost:8000", [], fetchImpl);
    await sendChatMessage(
      "http://localhost:8000",
      [],
      fetchImpl,
      undefined,
      undefined,
      true,
    );

    expect(sent[0]).not.toHaveProperty("telemetry_consent");
    expect(sent[1].telemetry_consent).toBe(true);
  });
});
