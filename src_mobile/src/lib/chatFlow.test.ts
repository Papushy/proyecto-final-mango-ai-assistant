import { describe, expect, it } from "vitest";
import type { ChatFlow } from "../api/chatClient";
import {
  FLOW_EXIT_MESSAGE,
  canContinueFlow,
  deletionResult,
  exitFlow,
  isInputLocked,
} from "./chatFlow";

const confirm: ChatFlow = { intent: "delete", step: "confirm" };

describe("chatFlow", () => {
  it("bloquea la escritura solo mientras el flujo espera un botón", () => {
    expect(isInputLocked(confirm)).toBe(true);
    expect(isInputLocked({ ...confirm, step: "popup" })).toBe(true);
    expect(isInputLocked({ ...confirm, step: "form" })).toBe(true);
    expect(isInputLocked({ ...confirm, step: "text" })).toBe(false);
    expect(isInputLocked({ ...confirm, step: "review" })).toBe(true);
    expect(isInputLocked(null)).toBe(false);
  });

  it("exige elegir un día cuando el servidor ofrece varios", () => {
    const flow = { ...confirm, days: ["lunes"] };
    expect(canContinueFlow(flow, "")).toBe(false);
    expect(canContinueFlow(flow, "lunes")).toBe(true);
    expect(canContinueFlow(confirm, "")).toBe(true);
  });

  it("dice si la rutina se ha eliminado o sigue guardada", () => {
    expect(deletionResult("miercoles", true).content).toBe(
      "He eliminado la rutina del miércoles.",
    );
    expect(deletionResult("lunes", false).content).toBe(
      "No se ha eliminado nada: la rutina del lunes sigue guardada.",
    );
  });

  it("deja el aviso de salida como último mensaje del asistente", () => {
    expect(exitFlow([{ role: "user", content: "borra" }])[1]).toEqual({
      role: "assistant",
      content: FLOW_EXIT_MESSAGE,
    });
  });
});
