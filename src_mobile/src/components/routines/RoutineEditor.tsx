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
import { DeleteRoutinePopup } from "../DeleteRoutinePopup";
import { ExerciseSummary } from "../ExerciseSummary";
import { RowMenu } from "../RowMenu";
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
  // Qué se va a borrar: la rutina o la posición de un ejercicio.
  const [confirming, setConfirming] = useState<"routine" | number | null>(null);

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
    await runMutation(async () => {
      await deleteRoutine(routine.weekday);
      await onDeleted();
    });
  }

  function removeLocalExercise(index: number) {
    setExercises((prev) => prev.filter((_, i) => i !== index));
  }

  // En una rutina nueva la acción principal es crearla.
  const creating = mode === "create";

  const metaFields = (
    <>
      {creating && freeWeekdays.length > 1 ? (
        <label className="field">
          <span>Día</span>
          <select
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
        </label>
      ) : null}
      <label className="field">
        <span>Nombre</span>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          disabled={busy}
        />
      </label>
      {!creating ? (
        <label className="field">
          <span>Día</span>
          <select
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
        </label>
      ) : null}
    </>
  );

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
        <h1>
          {creating
            ? "Nueva rutina"
            : weekdayLabel(routine?.weekday ?? createWeekday)}
        </h1>
      </header>

      {creating ? (
        <form id="new-routine" className="stack" onSubmit={handleCreate}>
          {metaFields}
        </form>
      ) : null}

      <section className="stack" aria-labelledby="exercises-heading">
        <h2 id="exercises-heading">Ejercicios</h2>

        <ul className="rows">
          {exercises.map((exercise, index) => {
            const position = index + 1;
            const isEditing = editingPosition === position;
            return (
              <li key={`${exercise.name}-${position}`} className="row">
                {isEditing && !weekdayUnsaved ? (
                  <ExerciseForm
                    submitLabel="Guardar ejercicio"
                    initial={exercise}
                    busy={busy}
                    secondary={creating}
                    onCancel={() => setEditingPosition(null)}
                    onSubmit={(next) => handleUpdateExercise(position, next)}
                  />
                ) : (
                  <>
                    <ExerciseSummary exercise={exercise} />
                    <RowMenu
                      label={`Acciones de ${exercise.name}`}
                      disabled={busy || weekdayUnsaved}
                      items={[
                        {
                          label: "Editar",
                          onSelect: () => setEditingPosition(position),
                        },
                        {
                          label: "Quitar",
                          danger: true,
                          onSelect: () => setConfirming(position),
                        },
                      ]}
                    />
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
          <p className="support">Sin ejercicios todavía.</p>
        ) : null}

        {addingExercise && !weekdayUnsaved && !atExerciseLimit ? (
          <ExerciseForm
            submitLabel={creating ? "Añadir a la lista" : "Añadir al servidor"}
            busy={busy}
            secondary={creating}
            onCancel={() => setAddingExercise(false)}
            onSubmit={handleAddExercise}
          />
        ) : null}
        {creating && !addingExercise && editingPosition === null ? (
          <button
            type="button"
            className="button button--text"
            onClick={() => setAddingExercise(true)}
            disabled={busy || weekdayUnsaved || atExerciseLimit}
          >
            Añadir ejercicio
          </button>
        ) : null}
      </section>

      {creating ? null : (
        <details className="disclosure" open={weekdayUnsaved || undefined}>
          <summary>Cambiar nombre o día</summary>
          <form className="stack" onSubmit={handlePatchMetadata}>
            {metaFields}
            <button type="submit" className="button button--text" disabled={busy}>
              Guardar nombre y día
            </button>
          </form>
        </details>
      )}

      {!creating && routine ? (
        <button
          type="button"
          className="button button--text button--danger"
          onClick={() => setConfirming("routine")}
          disabled={busy}
        >
          Eliminar rutina
        </button>
      ) : null}

      {confirming !== null ? (
        <DeleteRoutinePopup
          question={
            confirming === "routine"
              ? `¿Eliminar la rutina del ${weekdayLabel(routine?.weekday ?? createWeekday).toLowerCase()}?`
              : `¿Quitar «${exercises[confirming - 1]?.name}» de la rutina?`
          }
          confirmLabel={confirming === "routine" ? "Eliminar rutina" : "Quitar ejercicio"}
          busy={busy}
          error={null}
          onCancel={() => setConfirming(null)}
          onConfirm={() => {
            const target = confirming;
            setConfirming(null);
            if (target === "routine") {
              void handleDeleteRoutine();
            } else if (creating) {
              removeLocalExercise(target - 1);
            } else {
              void handleRemoveExercise(target);
            }
          }}
        />
      ) : null}

      <div className="dock">
        {error ? (
          <p className="form-message form-message--error" role="alert">
            {error}
          </p>
        ) : null}
        {creating ? (
          <button
            type="submit"
            form="new-routine"
            className="button button--primary"
            disabled={busy}
          >
            Crear rutina
          </button>
        ) : !addingExercise && editingPosition === null ? (
          <button
            type="button"
            className="button button--primary"
            onClick={() => setAddingExercise(true)}
            disabled={busy || weekdayUnsaved || atExerciseLimit}
          >
            Añadir ejercicio
          </button>
        ) : null}
      </div>
    </div>
  );
}
