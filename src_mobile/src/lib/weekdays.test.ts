import { describe, expect, it } from "vitest";
import { todayWeekday } from "./weekdays";

describe("todayWeekday", () => {
  it("traduce el día del dispositivo", () => {
    expect(todayWeekday(new Date(2026, 11, 14))).toBe("lunes");
    expect(todayWeekday(new Date(2026, 11, 20))).toBe("domingo");
  });
});
