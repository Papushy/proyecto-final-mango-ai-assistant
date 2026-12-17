import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { formatApiError } from "../api/apiError";
import type { Routine } from "../api/routinesClient";
import { listRoutines } from "../api/routinesClient";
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

  const freeWeekdays = useMemo(
    () => WEEKDAYS.filter((day) => !busyWeekdays.has(day)),
    [busyWeekdays],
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

  async function handleMutationDone() {
    await loadRoutines();
    setView({ kind: "list" });
  }

  const editingRoutine =
    view.kind === "edit"
      ? (routines.find((routine) => routine.weekday === view.weekday) ?? null)
      : null;

  if (view.kind !== "list") {
    return (
      <section className="screen" aria-label="Rutinas">
        <RoutineEditor
          mode={view.kind === "create" ? "create" : "edit"}
          routine={editingRoutine}
          initialCreateWeekday={view.kind === "create" ? view.weekday : ""}
          freeWeekdays={freeWeekdays}
          busyWeekdays={busyWeekdays}
          onSaved={handleMutationDone}
          onCancel={() => setView({ kind: "list" })}
          onDeleted={handleMutationDone}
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

      {dayRoutine ? (
        <RoutineTable
          key={dayRoutine.weekday}
          routine={dayRoutine}
          onChanged={(updated) =>
            setRoutines((current) =>
              current.map((routine) =>
                routine.weekday === updated.weekday ? updated : routine,
              ),
            )
          }
        />
      ) : !loading && !error ? (
        <p>
          {isToday ? "Hoy" : `El ${weekdayLabel(day).toLowerCase()}`} no hay
          rutina. Créala aquí o pídesela al asistente.
        </p>
      ) : null}

      <div className="stack stack--actions">
        {dayRoutine ? (
          <button
            type="button"
            className="button button--text"
            onClick={() => setView({ kind: "edit", weekday: dayRoutine.weekday })}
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

      {!error && !loading && !dayRoutine ? (
        <div className="dock">
          <button
            type="button"
            className="button button--primary"
            onClick={() => setView({ kind: "create", weekday: day })}
          >
            Crear rutina
          </button>
        </div>
      ) : null}
    </section>
  );
}
