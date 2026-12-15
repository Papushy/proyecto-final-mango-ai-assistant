import { afterEach, describe, expect, it, vi } from "vitest";
import { DPIA_ASSET_PATH, loadDpiaDocument } from "./dpiaDocument";

describe("loadDpiaDocument", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("carga el markdown empaquetado en /docs/dpia.md", async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      text: async () => "# Evaluación de impacto",
    }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(loadDpiaDocument()).resolves.toBe("# Evaluación de impacto");
    expect(fetchMock).toHaveBeenCalledWith(DPIA_ASSET_PATH);
    expect(DPIA_ASSET_PATH).toBe("/docs/dpia.md");
  });

  it("falla si el recurso no está disponible", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 404,
        text: async () => "",
      })),
    );

    await expect(loadDpiaDocument()).rejects.toThrow("DPIA_UNAVAILABLE:404");
  });
});
