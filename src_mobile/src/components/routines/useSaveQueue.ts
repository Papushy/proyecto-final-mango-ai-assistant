import { useRef, useState } from "react";
import { formatApiError } from "../../api/apiError";
import type { Routine } from "../../shared/routine";

/** Los guardados van en fila para que las posiciones no se crucen. */
export function useSaveQueue(onChanged: (routine: Routine) => void) {
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  function run(task: () => Promise<Routine>): Promise<boolean> {
    const result = queue.current.then(async () => {
      setError(null);
      setStatus("Guardando…");
      try {
        onChanged(await task());
        setStatus("Guardado.");
        return true;
      } catch (err) {
        setStatus(null);
        setError(formatApiError(err));
        return false;
      }
    });
    queue.current = result;
    return result;
  }

  return { run, status, error, setError };
}
