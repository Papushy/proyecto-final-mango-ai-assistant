import { beforeEach, describe, expect, it, vi } from "vitest";
import { load } from "@tauri-apps/plugin-store";

const mockStore = { get: vi.fn(), set: vi.fn(), save: vi.fn() };

vi.mock("@tauri-apps/plugin-store", () => ({
  load: vi.fn(async () => mockStore),
}));

describe("settingsStore", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.mocked(load).mockClear();
  });

  it("abre settings.json una sola vez", async () => {
    const { settingsStore } = await import("./settingsStore");
    const first = settingsStore();
    const second = settingsStore();
    await first;
    expect(second).toBe(first);
    expect(load).toHaveBeenCalledTimes(1);
    expect(load).toHaveBeenCalledWith("settings.json", { autoSave: true });
  });
});
