import { useCallback, useEffect, useMemo, useState } from "react";
import { formatApiError } from "../api/apiError";
import type { Routine } from "../api/routinesClient";
import { listRoutines } from "../api/routinesClient";
import { RoutineEditor } from "../components/routines/RoutineEditor";
import {
  WEEKDAYS,
  weekdayLabel,
  weekdaySortIndex,
} from "../lib/weekdays";

type RoutinesPageProps = {
  serverConfigVersion?: number;
};

type ViewState =
  | { kind: "list" }
  | { kind: "create"; weekday: string }
  | { kind: "edit"; weekday: string };

export function RoutinesPage({ serverConfigVersion = 0 }: RoutinesPageProps) {
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<ViewState>({ kind: "list" });

  const sortedRoutines = useMemo(
    () =>
      [...routines].sort(
        (a, b) => weekdaySortIndex(a.weekday) - weekdaySortIndex(b.weekday),
      ),
    [routines],
  );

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
      setRoutines(data);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRoutines();
  }, [loadRoutines, serverConfigVersion]);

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
      <section className="screen" aria-labelledby="routines-heading">
        <header className="screen-header">
          <h1 id="routines-heading">Rutinas</h1>
        </header>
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

  return (
    <section className="screen" aria-labelledby="routines-heading">
      <header className="screen-header">
        <h1 id="routines-heading">Rutinas</h1>
        <p className="screen-subtitle">
          Gestiona tus rutinas semanales en el servidor local, sin usar el chat.
        </p>
      </header>

      <div className="routines-toolbar">
        <button
          type="button"
          className="button button--secondary button--small"
          onClick={() => void loadRoutines()}
          disabled={loading}
        >
          Recargar
        </button>
        {freeWeekdays.length > 0 ? (
          <button
            type="button"
            className="button button--primary button--small"
            onClick={() =>
              setView({ kind: "create", weekday: freeWeekdays[0] })
            }
            disabled={loading}
          >
            Nueva rutina
          </button>
        ) : null}
      </div>

      {loading ? (
        <p className="status-message" aria-live="polite">
          Cargando rutinas…
        </p>
      ) : null}

      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}

      {!loading && !error && sortedRoutines.length === 0 ? (
        <div className="placeholder-card">
          <p>No hay rutinas guardadas. Crea la primera con «Nueva rutina».</p>
        </div>
      ) : null}

      {!loading && sortedRoutines.length > 0 ? (
        <ul className="routine-list">
          {sortedRoutines.map((routine) => (
            <li key={routine.weekday}>
              <article className="routine-card">
                <div className="routine-card__main">
                  <h2 className="routine-card__title">
                    {weekdayLabel(routine.weekday)}
                  </h2>
                  <p className="routine-card__name">{routine.name}</p>
                  <p className="routine-card__meta">
                    {routine.exercises.length} ejercicio
                    {routine.exercises.length === 1 ? "" : "s"}
                  </p>
                </div>
                <button
                  type="button"
                  className="button button--secondary button--small"
                  onClick={() =>
                    setView({ kind: "edit", weekday: routine.weekday })
                  }
                >
                  Editar
                </button>
              </article>
            </li>
          ))}
        </ul>
      ) : null}

      {freeWeekdays.length > 1 ? (
        <p className="screen-subtitle">
          Días libres:{" "}
          {freeWeekdays.map((day) => weekdayLabel(day)).join(", ")}
        </p>
      ) : null}
    </section>
  );
}