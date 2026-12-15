import { describe, expect, it } from "vitest";
import {
  DEFAULT_SERVER_BASE_URL,
  normalizeBaseUrl,
} from "./serverConfig";

describe("normalizeBaseUrl", () => {
  it("recorta espacios y barras finales", () => {
    expect(normalizeBaseUrl("  http://127.0.0.1:8000///  ")).toBe(
      "http://127.0.0.1:8000",
    );
  });
});

describe("DEFAULT_SERVER_BASE_URL", () => {
  it("es la URL de desarrollo local documentada", () => {
    expect(DEFAULT_SERVER_BASE_URL).toBe("http://127.0.0.1:8000");
  });
});