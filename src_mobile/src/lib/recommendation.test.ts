import { describe, expect, it } from "vitest";
import {
  emptyForm,
  isFormComplete,
  savedMessage,
  toggleValue,
} from "./recommendation";

describe("recommendation", () => {
  it("pide todos los datos salvo las lesiones", () => {
    const form = {
      ...emptyForm("lunes"),
      objective: "fuerza",
      level: "intermedio",
      equipment: ["barra"],
    };

    expect(isFormComplete(form)).toBe(false);
    expect(isFormComplete({ ...form, muscle_groups: ["pecho"] })).toBe(true);
  });

  it("marca y desmarca una opción", () => {
    expect(toggleValue([], "codo")).toEqual(["codo"]);
    expect(toggleValue(["codo"], "codo")).toEqual([]);
  });

  it("nombra el día guardado", () => {
    expect(savedMessage("Empuje", "miercoles")).toBe(
      "He guardado la rutina «Empuje» el miércoles.",
    );
  });
});
