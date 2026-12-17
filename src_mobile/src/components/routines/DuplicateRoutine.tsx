import { useState } from "react";
import { formatApiError } from "../../api/apiError";
import { getRoutine, saveRoutine } from "../../api/routinesClient";
import { WEEKDAYS, weekdayLabel } from "../../lib/weekdays";
import { DeleteRoutinePopup } from "../DeleteRoutinePopup";

type DuplicateRoutineProps = {
  weekday: string;
  busyWeekdays: Set<string>;
  onDuplicated: (weekday: string) => void | Promise<void>;
};

export function DuplicateRoutine({
  weekday,
  busyWeekdays,
  onDuplicated,
}: DuplicateRoutineProps) {
  const [target, setTarget] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function duplicate(replace: boolean) {
    setConfirming(false);
    setBusy(true);
    setError(null);
    try {
      // Se relee para copiar también lo que se acaba de escribir.
      const { name, exercises } = await getRoutine(weekday);
      await saveRoutine(target, { name, exercises }, replace);
      await onDuplicated(target);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <details className="disclosure">
      <summary>Duplicar en otro día</summary>
      <label className="field">
        <span>Copiar al</span>
        <select
          value={target}
          onChange={(event) => setTarget(event.target.value)}
          disabled={busy}
        >
          <option value="">Elige un día…</option>
          {WEEKDAYS.filter((day) => day !== weekday).map((day) => (
            <option key={day} value={day}>
              {weekdayLabel(day)}
              {busyWeekdays.has(day) ? " (ocupado)" : ""}
            </option>
          ))}
        </select>
      </label>
      <button
        type="button"
        className="button button--text"
        disabled={busy || !target}
        onClick={() =>
          busyWeekdays.has(target)
            ? setConfirming(true)
            : void duplicate(false)
        }
      >
        {busy ? "Duplicando…" : "Duplicar rutina"}
      </button>
      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}
      {confirming ? (
        <DeleteRoutinePopup
          question={`El ${weekdayLabel(target).toLowerCase()} ya tiene una rutina. ¿La reemplazas?`}
          confirmLabel="Reemplazar rutina"
          busy={busy}
          error={null}
          onCancel={() => setConfirming(false)}
          onConfirm={() => void duplicate(true)}
        />
      ) : null}
    </details>
  );
}
