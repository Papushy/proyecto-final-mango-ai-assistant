import { describe, expect, it } from "vitest";
import { parsePositiveInteger } from "./exerciseNumbers";

describe("parsePositiveInteger", () => {
  it("acepta enteros mayores que cero", () => {
    expect(parsePositiveInteger("1")).toBe(1);
    expect(parsePositiveInteger(" 12 ")).toBe(12);
  });

  it("rechaza decimales, ceros y texto", () => {
    expect(parsePositiveInteger("3.5")).toBeNull();
    expect(parsePositiveInteger("3,5")).toBeNull();
    expect(parsePositiveInteger("0")).toBeNull();
    expect(parsePositiveInteger("-2")).toBeNull();
    expect(parsePositiveInteger("3e1")).toBeNull();
    expect(parsePositiveInteger("")).toBeNull();
  });
});
