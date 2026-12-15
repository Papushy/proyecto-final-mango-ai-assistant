import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  DEFAULT_SERVER_BASE_URL,
  normalizeBaseUrl,
} from "./serverConfig";

const storeState = new Map<string, unknown>();

const mockStore = {
  get: vi.fn(async (key: string) => storeState.get(key)),
  set: vi.fn(async (key: string, value: unknown) => {
    storeState.set(key, value);
  }),
  save: vi.fn(async () => undefined),
};

vi.mock("@tauri-apps/plugin-store", () => ({
  load: vi.fn(async () => mockStore),
}));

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

describe("getServerBaseUrl", () => {
  beforeEach(() => {
    storeState.clear();
    vi.resetModules();
    mockStore.get.mockClear();
    mockStore.set.mockClear();
    mockStore.save.mockClear();
  });

  it("devuelve la URL persistida si existe", async () => {
    storeState.set("server_base_url", "http://192.168.1.10:8000/");
    const { getServerBaseUrl } = await import("./serverConfig");
    await expect(getServerBaseUrl()).resolves.toBe("http://192.168.1.10:8000");
  });

  it("cae al valor por defecto si el store está vacío", async () => {
    const { getServerBaseUrl } = await import("./serverConfig");
    await expect(getServerBaseUrl()).resolves.toBe(DEFAULT_SERVER_BASE_URL);
  });
});