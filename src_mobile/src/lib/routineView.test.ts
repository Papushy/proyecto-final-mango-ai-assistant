import { describe, expect, it } from "vitest";
import {
  isEditWeekdayUnsaved,
  MAX_ROUTINE_EXERCISES,
  reconcileRoutineView,
} from "./routineView";

describe("reconcileRoutineView", () => {
  it("vuelve al listado si la rutina editada ya no está", () => {
    expect(
      reconcileRoutineView({ kind: "edit", weekday: "lunes" }, [
        { weekday: "martes" },
      ]),
    ).toEqual({ view: { kind: "list" }, lostEdit: true });
  });

  it("conserva el editor si la rutina sigue en la lista", () => {
    const view = { kind: "edit" as const, weekday: "lunes" };
    expect(
      reconcileRoutineView(view, [{ weekday: "lunes" }, { weekday: "martes" }]),
    ).toEqual({ view, lostEdit: false });
  });

  it("no cierra la creación ni el listado", () => {
    expect(reconcileRoutineView({ kind: "list" }, [])).toEqual({
      view: { kind: "list" },
      lostEdit: false,
    });
    const create = { kind: "create" as const, weekday: "lunes" };
    expect(reconcileRoutineView(create, [])).toEqual({
      view: create,
      lostEdit: false,
    });
  });
});

describe("isEditWeekdayUnsaved", () => {
  it("es cierto si el día mostrado no es el guardado", () => {
    expect(isEditWeekdayUnsaved("edit", "lunes", "martes")).toBe(true);
  });

  it("es falso si el día coincide o estás creando", () => {
    expect(isEditWeekdayUnsaved("edit", "lunes", "lunes")).toBe(false);
    expect(isEditWeekdayUnsaved("create", "lunes", "martes")).toBe(false);
    expect(isEditWeekdayUnsaved("edit", undefined, "martes")).toBe(false);
  });

  it("comparte el tope de ejercicios con el servidor", () => {
    expect(MAX_ROUTINE_EXERCISES).toBe(20);
  });
});
