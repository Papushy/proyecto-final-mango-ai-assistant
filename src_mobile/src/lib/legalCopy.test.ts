import { describe, expect, it } from "vitest";
import {
  DPIA_CLOSE_LABEL,
  DPIA_LOCAL_HINT,
  DPIA_LOCAL_PATH,
  DPIA_OPEN_LABEL,
} from "./legalCopy";

describe("información DPIA", () => {
  it("apunta al fichero local del proyecto, no a un repositorio ajeno", () => {
    expect(DPIA_LOCAL_PATH).toBe("docs/dpia.md");
    expect(DPIA_LOCAL_HINT).toContain("docs/dpia.md");
    expect(DPIA_LOCAL_HINT).toContain("Abrir evaluación de impacto");
    expect(DPIA_OPEN_LABEL).toContain("docs/dpia.md");
    expect(DPIA_CLOSE_LABEL.length).toBeGreaterThan(0);
    expect(DPIA_LOCAL_HINT.toLowerCase()).not.toContain("github.com");
    expect(DPIA_OPEN_LABEL.toLowerCase()).not.toContain("github.com");
  });
});
