import { FormEvent, useMemo, useState } from "react";
import { formatApiError } from "../../api/apiError";
import type { Routine, RoutineExercise } from "../../api/routinesClient";
import {
  deleteExercise,
  deleteRoutine,
  editExercise,
  editRoutine,
  getRoutine,
  saveExercise,
  saveRoutine,
} from "../../api/routinesClient";
import {
  isEditWeekdayUnsaved,
  MAX_ROUTINE_EXERCISES,
  MAX_ROUTINE_EXERCISES_MESSAGE,
  UNSAVED_WEEKDAY_MESSAGE,
} from "../../lib/routineView";
import { WEEKDAYS, weekdayLabel } from "../../lib/weekdays";
import { ExerciseForm } from "./ExerciseForm";

type RoutineEditorProps = {
  mode: "create" | "edit";
  routine: Routine | null;
  initialCreateWeekday: string;
  freeWeekdays: readonly string[];
  busyWeekdays: Set<string>;
  onSaved: () => void | Promise<void>;
  onCancel: () => void;
  onDeleted: () => void | Promise<void>;
};

export function RoutineEditor({
  mode,
  routine,
  initialCreateWeekday,
  freeWeekdays,
  busyWeekdays,
  onSaved,
  onCancel,
  onDeleted,
}: RoutineEditorProps) {
  const [createWeekday, setCreateWeekday] = useState(
    initialCreateWeekday || freeWeekdays[0] || "lunes",
  );
  const sourceWeekday = routine?.weekday ?? createWeekday;
  const [name, setName] = useState(routine?.name ?? "");
  const [newWeekday, setNewWeekday] = useState(sourceWeekday);
  const [exercises, setExercises] = useState<RoutineExercise[]>(
    routine?.exercises ?? [],
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [addingExercise, setAddingExercise] = useState(mode === "create");
  const [editingPosition, setEditingPosition] = useState<number | null>(null);

  const weekdayOptions = useMemo(() => {
    return WEEKDAYS.filter(
      (day) => day === sourceWeekday || !busyWeekdays.has(day),
    );
  }, [busyWeekdays, sourceWeekday]);

  const weekdayUnsaved = isEditWeekdayUnsaved(
    mode,
    routine?.weekday,
    newWeekday,
  );
  const atExerciseLimit = exercises.length >= MAX_ROUTINE_EXERCISES;

  function ensureWeekdaySaved(): boolean {
    if (!weekdayUnsaved) {
      return true;
    }
    setError(UNSAVED_WEEKDAY_MESSAGE);
    setAddingExercise(false);
    setEditingPosition(null);
    return false;
  }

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

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError("El nombre de la rutina es obligatorio.");
      return;
    }
    if (exercises.length === 0) {
      setError("Añade al menos un ejercicio.");
      return;
    }
    await runMutation(async () => {
      await saveRoutine(
        createWeekday,
        { name: name.trim(), exercises },
        false,
      );
      await onSaved();
    });
  }

  async function handlePatchMetadata(event: FormEvent) {
    event.preventDefault();
    if (!routine) {
      return;
    }
    if (!name.trim()) {
      setError("El nombre de la rutina es obligatorio.");
      return;
    }
    await runMutation(async () => {
      await editRoutine(routine.weekday, {
        name: name.trim(),
        new_weekday: newWeekday,
      });
      await onSaved();
    });
  }

  async function handleAddExercise(exercise: RoutineExercise) {
    if (exercises.length >= MAX_ROUTINE_EXERCISES) {
      setError(MAX_ROUTINE_EXERCISES_MESSAGE);
      setAddingExercise(false);
      return;
    }
    if (mode === "create") {
      setExercises((prev) => [...prev, exercise]);
      setAddingExercise(false);
      return;
    }
    if (!routine) {
      return;
    }
    if (!ensureWeekdaySaved()) {
      return;
    }
    await runMutation(async () => {
      const updated = await saveExercise(routine.weekday, exercise);
      setExercises(updated.exercises);
      setAddingExercise(false);
    });
  }

  async function handleUpdateExercise(
    position: number,
    exercise: RoutineExercise,
  ) {
    if (mode === "create") {
      setExercises((prev) =>
        prev.map((item, index) => (index === position - 1 ? exercise : item)),
      );
      setEditingPosition(null);
      return;
    }
    if (!routine) {
      return;
    }
    if (!ensureWeekdaySaved()) {
      return;
    }
    await runMutation(async () => {
      const updated = await editExercise(routine.weekday, position, exercise);
      setExercises(updated.exercises);
      setEditingPosition(null);
    });
  }

  async function handleRemoveExercise(position: number) {
    if (mode === "create") {
      setExercises((prev) => prev.filter((_, index) => index !== position - 1));
      return;
    }
    if (!routine) {
      return;
    }
    if (!ensureWeekdaySaved()) {
      return;
    }
    await runMutation(async () => {
      await deleteExercise(routine.weekday, position);
      const fresh = await getRoutine(routine.weekday);
      setExercises(fresh.exercises);
    });
  }

  async function handleDeleteRoutine() {
    if (!routine) {
      return;
    }
    const label = weekdayLabel(routine.weekday);
    if (!window.confirm(`¿Eliminar la rutina del ${label}?`)) {
      return;
    }
    await runMutation(async () => {
      await deleteRoutine(routine.weekday);
      await onDeleted();
    });
  }

  function removeLocalExercise(index: number) {
    setExercises((prev) => prev.filter((_, i) => i !== index));
  }

  return (
    <div className="routine-editor">
      <header className="routine-editor__header">
        <h2 className="routine-editor__title">
          {mode === "create"
            ? `Nueva rutina (${weekdayLabel(createWeekday)})`
            : `Editar ${weekdayLabel(routine?.weekday ?? createWeekday)}`}
        </h2>
        <button
          type="button"
          className="button button--ghost button--small"
          onClick={onCancel}
          disabled={busy}
        >
          Volver
        </button>
      </header>

      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}

      <form
        className="routine-meta-form"
        onSubmit={mode === "create" ? handleCreate : handlePatchMetadata}
      >
        {mode === "create" && freeWeekdays.length > 1 ? (
          <>
            <label className="settings-form__label" htmlFor="create-weekday">
              Día
            </label>
            <select
              id="create-weekday"
              className="settings-form__input"
              value={createWeekday}
              onChange={(e) => setCreateWeekday(e.target.value)}
              disabled={busy}
            >
              {freeWeekdays.map((day) => (
                <option key={day} value={day}>
                  {weekdayLabel(day)}
                </option>
              ))}
            </select>
          </>
        ) : null}
        <label className="settings-form__label" htmlFor="routine-name">
          Nombre
        </label>
        <input
          id="routine-name"
          className="settings-form__input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          disabled={busy}
        />
        {mode === "edit" ? (
          <>
            <label className="settings-form__label" htmlFor="routine-weekday">
              Día
            </label>
            <select
              id="routine-weekday"
              className="settings-form__input"
              value={newWeekday}
              onChange={(e) => setNewWeekday(e.target.value)}
              disabled={busy}
            >
              {weekdayOptions.map((day) => (
                <option key={day} value={day}>
                  {weekdayLabel(day)}
                </option>
              ))}
            </select>
            <button
              type="submit"
              className="button button--secondary"
              disabled={busy}
            >
              Guardar nombre y día
            </button>
          </>
        ) : (
          <button
            type="submit"
            className="button button--primary"
            disabled={busy}
          >
            Crear rutina
          </button>
        )}
      </form>

      <section className="routine-exercises" aria-labelledby="exercises-heading">
        <div className="routine-exercises__header">
          <h3 id="exercises-heading">Ejercicios</h3>
          {!addingExercise && editingPosition === null ? (
            <button
              type="button"
              className="button button--secondary button--small"
              onClick={() => setAddingExercise(true)}
              disabled={busy || weekdayUnsaved || atExerciseLimit}
            >
              Añadir
            </button>
          ) : null}
        </div>

        <ul className="routine-exercises__list">
          {exercises.map((exercise, index) => {
            const position = index + 1;
            const isEditing = editingPosition === position;
            return (
              <li key={`${exercise.name}-${position}`} className="exercise-card">
                {isEditing && !weekdayUnsaved ? (
                  <ExerciseForm
                    submitLabel="Guardar ejercicio"
                    initial={exercise}
                    busy={busy}
                    onCancel={() => setEditingPosition(null)}
                    onSubmit={(next) => handleUpdateExercise(position, next)}
                  />
                ) : (
                  <>
                    <div className="exercise-card__body">
                      <p className="exercise-card__name">{exercise.name}</p>
                      <p className="exercise-card__meta">
                        {exercise.sets}×{exercise.reps}
                        {exercise.weight_kg != null
                          ? ` · ${exercise.weight_kg} kg`
                          : ""}
                      </p>
                    </div>
                    <div className="button-row button-row--tight">
                      <button
                        type="button"
                        className="button button--ghost button--small"
                        onClick={() => setEditingPosition(position)}
                        disabled={busy || weekdayUnsaved}
                      >
                        Editar
                      </button>
                      <button
                        type="button"
                        className="button button--danger button--small"
                        onClick={() =>
                          mode === "create"
                            ? removeLocalExercise(index)
                            : handleRemoveExercise(position)
                        }
                        disabled={busy || weekdayUnsaved}
                      >
                        Quitar
                      </button>
                    </div>
                  </>
                )}
              </li>
            );
          })}
        </ul>

        {weekdayUnsaved ? (
          <p className="form-message" role="status">
            {UNSAVED_WEEKDAY_MESSAGE}
          </p>
        ) : null}
        {atExerciseLimit ? (
          <p className="form-message" role="status">
            {MAX_ROUTINE_EXERCISES_MESSAGE}
          </p>
        ) : null}

        {exercises.length === 0 ? (
          <p className="routine-exercises__empty">Sin ejercicios todavía.</p>
        ) : null}

        {addingExercise && !weekdayUnsaved && !atExerciseLimit ? (
          <ExerciseForm
            submitLabel={mode === "create" ? "Añadir a la lista" : "Añadir al servidor"}
            busy={busy}
            onCancel={() => setAddingExercise(false)}
            onSubmit={handleAddExercise}
          />
        ) : null}
      </section>

      {mode === "edit" && routine ? (
        <button
          type="button"
          className="button button--danger"
          onClick={handleDeleteRoutine}
          disabled={busy}
        >
          Eliminar rutina
        </button>
      ) : null}
    </div>
  );
}