import { describe, expect, it } from "vitest";
import { contradictsBeginner } from "./beginnerSetting";

describe("contradictsBeginner", () => {
  it("solo avisa si un principiante pide otro nivel", () => {
    expect(contradictsBeginner(true, "intermedio")).toBe(true);
    expect(contradictsBeginner(true, "avanzado")).toBe(true);
    expect(contradictsBeginner(true, "principiante")).toBe(false);
    expect(contradictsBeginner(false, "avanzado")).toBe(false);
  });
});
