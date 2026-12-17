import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { formatApiError } from "../api/apiError";
import type { Routine } from "../api/routinesClient";
import { listRoutines } from "../api/routinesClient";
import { DuplicateRoutine } from "../components/routines/DuplicateRoutine";
import { RoutineEditor } from "../components/routines/RoutineEditor";
import { RoutineTable } from "../components/routines/RoutineTable";
import {
  MISSING_EDITED_ROUTINE_MESSAGE,
  reconcileRoutineView,
  type RoutineViewState,
} from "../lib/routineView";
import { todayWeekday, WEEKDAYS, weekdayLabel } from "../lib/weekdays";

type RoutinesPageProps = {
  serverConfigVersion?: number;
  /** Cambia cuando las rutinas se modifican desde otra pantalla. */
  routinesVersion?: number;
};

export function RoutinesPage({
  serverConfigVersion = 0,
  routinesVersion = 0,
}: RoutinesPageProps) {
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<RoutineViewState>({ kind: "list" });
  const viewRef = useRef(view);
  viewRef.current = view;

  const [day, setDay] = useState<string>(() => todayWeekday());

  const busyWeekdays = useMemo(
    () => new Set(routines.map((routine) => routine.weekday)),
    [routines],
  );

  const loadRoutines = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listRoutines();
      const next = reconcileRoutineView(viewRef.current, data);
      setRoutines(data);
      setView(next.view);
      if (next.lostEdit) {
        setError(MISSING_EDITED_ROUTINE_MESSAGE);
      }
    } catch (err) {
      setRoutines([]);
      setView({ kind: "list" });
      setError(formatApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRoutines();
  }, [loadRoutines, serverConfigVersion, routinesVersion]);

  async function showDay(weekday: string) {
    await loadRoutines();
    setDay(weekday);
    setView({ kind: "list" });
  }

  const editingRoutine =
    view.kind === "edit"
      ? (routines.find((routine) => routine.weekday === view.weekday) ?? null)
      : null;

  if (editingRoutine) {
    return (
      <section className="screen" aria-label="Rutinas">
        <RoutineEditor
          routine={editingRoutine}
          busyWeekdays={busyWeekdays}
          onSaved={showDay}
          onCancel={() => setView({ kind: "list" })}
          onDeleted={() => showDay(day)}
        />
      </section>
    );
  }

  const dayRoutine = routines.find((routine) => routine.weekday === day) ?? null;
  const isToday = day === todayWeekday();

  return (
    <section className="screen" aria-labelledby="routines-heading">
      <header className="screen-header">
        <h1 id="routines-heading">
          {dayRoutine ? dayRoutine.name : "Rutinas"}
        </h1>
        <label className="field">
          <span>{isToday ? "Hoy" : "Día"}</span>
          <select value={day} onChange={(event) => setDay(event.target.value)}>
            {WEEKDAYS.map((value) => (
              <option key={value} value={value}>
                {weekdayLabel(value)}
              </option>
            ))}
          </select>
        </label>
      </header>

      {loading ? (
        <p className="support" aria-live="polite">
          Cargando rutinas…
        </p>
      ) : null}

      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}

      {!loading && !error && !dayRoutine ? (
        <p>
          {isToday ? "Hoy" : `El ${weekdayLabel(day).toLowerCase()}`} no hay
          rutina. Pulsa + para empezarla.
        </p>
      ) : null}

      {dayRoutine || (!loading && !error) ? (
        <RoutineTable
          key={day}
          routine={dayRoutine ?? { weekday: day, name: "", exercises: [] }}
          exists={dayRoutine !== null}
          onChanged={(updated) =>
            setRoutines((current) => [
              ...current.filter(
                (routine) => routine.weekday !== updated.weekday,
              ),
              updated,
            ])
          }
        />
      ) : null}

      <div className="stack stack--actions">
        {dayRoutine && dayRoutine.exercises.length > 0 ? (
            <DuplicateRoutine
              key={day}
              weekday={day}
              busyWeekdays={busyWeekdays}
              onDuplicated={showDay}
            />
          ) : null}
          {dayRoutine ? (
            <button
              type="button"
              className="button button--text"
              onClick={() =>
                setView({ kind: "edit", weekday: dayRoutine.weekday })
              }
            >
              Cambiar nombre, día o eliminar
            </button>
          ) : null}
          <button
            type="button"
            className="button button--text"
            onClick={() => void loadRoutines()}
            disabled={loading}
          >
            Recargar rutinas
          </button>
      </div>
    </section>
  );
}
