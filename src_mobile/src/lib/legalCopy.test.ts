import { describe, expect, it } from "vitest";
import { DPIA_LOCAL_HINT, DPIA_LOCAL_PATH } from "./legalCopy";

describe("información DPIA", () => {
  it("apunta al fichero local del proyecto, no a un repositorio ajeno", () => {
    expect(DPIA_LOCAL_PATH).toBe("docs/dpia.md");
    expect(DPIA_LOCAL_HINT).toContain("docs/dpia.md");
    expect(DPIA_LOCAL_HINT.toLowerCase()).not.toContain("github.com");
  });
});
