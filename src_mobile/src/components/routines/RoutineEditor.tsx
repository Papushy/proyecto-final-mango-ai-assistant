import { FormEvent, useState } from "react";
import { formatApiError } from "../../api/apiError";
import type { Routine } from "../../api/routinesClient";
import { deleteRoutine, editRoutine } from "../../api/routinesClient";
import { WEEKDAYS, weekdayLabel } from "../../lib/weekdays";
import { DeleteRoutinePopup } from "../DeleteRoutinePopup";

type RoutineEditorProps = {
  routine: Routine;
  busyWeekdays: Set<string>;
  onSaved: (weekday: string) => void | Promise<void>;
  onCancel: () => void;
  onDeleted: () => void | Promise<void>;
};

/** Nombre, día y borrado; los ejercicios se editan en la tabla. */
export function RoutineEditor({
  routine,
  busyWeekdays,
  onSaved,
  onCancel,
  onDeleted,
}: RoutineEditorProps) {
  const [name, setName] = useState(routine.name);
  const [newWeekday, setNewWeekday] = useState(routine.weekday);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);

  async function runMutation(task: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await task();
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError("El nombre de la rutina es obligatorio.");
      return;
    }
    await runMutation(async () => {
      await editRoutine(routine.weekday, {
        name: name.trim(),
        new_weekday: newWeekday,
      });
      await onSaved(newWeekday);
    });
  }

  return (
    <div className="screen">
      <header className="screen-header">
        <button
          type="button"
          className="button button--text"
          onClick={onCancel}
          disabled={busy}
        >
          Volver
        </button>
        <h1>{weekdayLabel(routine.weekday)}</h1>
      </header>

      <form id="routine-meta" className="stack" onSubmit={handleSubmit}>
        <label className="field">
          <span>Nombre</span>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            disabled={busy}
          />
        </label>
        <label className="field">
          <span>Día</span>
          <select
            value={newWeekday}
            onChange={(e) => setNewWeekday(e.target.value)}
            disabled={busy}
          >
            {WEEKDAYS.filter(
              (day) => day === routine.weekday || !busyWeekdays.has(day),
            ).map((day) => (
              <option key={day} value={day}>
                {weekdayLabel(day)}
              </option>
            ))}
          </select>
        </label>
      </form>

      <button
        type="button"
        className="button button--text button--danger"
        onClick={() => setConfirming(true)}
        disabled={busy}
      >
        Eliminar rutina
      </button>

      {confirming ? (
        <DeleteRoutinePopup
          question={`¿Eliminar la rutina del ${weekdayLabel(routine.weekday).toLowerCase()}?`}
          confirmLabel="Eliminar rutina"
          busy={busy}
          error={null}
          onCancel={() => setConfirming(false)}
          onConfirm={() => {
            setConfirming(false);
            void runMutation(async () => {
              await deleteRoutine(routine.weekday);
              await onDeleted();
            });
          }}
        />
      ) : null}

      <div className="dock">
        {error ? (
          <p className="form-message form-message--error" role="alert">
            {error}
          </p>
        ) : null}
        <button
          type="submit"
          form="routine-meta"
          className="button button--primary"
          disabled={busy}
        >
          Guardar nombre y día
        </button>
      </div>
    </div>
  );
}
