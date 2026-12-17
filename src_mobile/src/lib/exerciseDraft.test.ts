import { describe, expect, it } from "vitest";
import { fromDraft, toDraft } from "./exerciseDraft";

describe("fromDraft", () => {
  it("admite celdas vacías", () => {
    expect(fromDraft({ ...toDraft(), name: " Remo " })).toEqual({
      exercise: { name: "Remo", sets: null, reps: null, weight_kg: null },
    });
  });

  it("admite la coma decimal", () => {
    const result = fromDraft({ name: "Remo", sets: "3", reps: "8", weight: "22,5" });
    expect(result).toEqual({
      exercise: { name: "Remo", sets: 3, reps: 8, weight_kg: 22.5 },
    });
  });

  it("rechaza lo que no es un número", () => {
    expect(fromDraft({ name: "Remo", sets: "0", reps: "", weight: "" })).toHaveProperty("error");
    expect(fromDraft({ name: "Remo", sets: "", reps: "", weight: "-1" })).toHaveProperty("error");
    expect(fromDraft(toDraft())).toHaveProperty("error");
  });
});
