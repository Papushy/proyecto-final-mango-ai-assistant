import { useRef, useState } from "react";
import { formatApiError } from "../../api/apiError";
import type { Routine, RoutineExercise } from "../../api/routinesClient";
import {
  deleteExercise,
  editExercise,
  getRoutine,
  saveExercise,
} from "../../api/routinesClient";
import { fromDraft, toDraft, type ExerciseDraft } from "../../lib/exerciseDraft";
import {
  MAX_ROUTINE_EXERCISES,
  MAX_ROUTINE_EXERCISES_MESSAGE,
} from "../../lib/routineView";
import { DeleteRoutinePopup } from "../DeleteRoutinePopup";

const CELLS = [
  { key: "sets", label: "Series", mode: "numeric" },
  { key: "reps", label: "Reps", mode: "numeric" },
  { key: "weight", label: "Kg", mode: "decimal" },
] as const;

type RoutineTableProps = {
  routine: Routine;
  onChanged: (routine: Routine) => void;
};

/** La hoja del cuaderno: cada fila se guarda al salir de ella. */
export function RoutineTable({ routine, onChanged }: RoutineTableProps) {
  const [newName, setNewName] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [removing, setRemoving] = useState<number | null>(null);
  // Los cambios van en fila para que las posiciones no se crucen.
  const queue = useRef<Promise<void>>(Promise.resolve());
  const full = routine.exercises.length >= MAX_ROUTINE_EXERCISES;

  function run(task: () => Promise<Routine>) {
    queue.current = queue.current.then(async () => {
      setError(null);
      setStatus("Guardando…");
      try {
        onChanged(await task());
        setStatus("Guardado.");
      } catch (err) {
        setStatus(null);
        setError(formatApiError(err));
      }
    });
  }

  function add() {
    const result = fromDraft({ ...toDraft(), name: newName });
    if ("error" in result) {
      setError(result.error);
      return;
    }
    setNewName("");
    run(() => saveExercise(routine.weekday, result.exercise));
  }

  return (
    <div className="stack">
      <table className="routine-table">
        <thead>
          <tr>
            <th scope="col">Ejercicio</th>
            {CELLS.map((cell) => (
              <th key={cell.key} scope="col">
                {cell.label}
              </th>
            ))}
            <th scope="col">
              <span className="visually-hidden">Quitar</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {routine.exercises.map((exercise, index) => (
            <Row
              // Si el servidor cambia la fila, se vuelve a rellenar.
              key={`${index}-${JSON.stringify(exercise)}`}
              exercise={exercise}
              onSave={(next) =>
                run(() => editExercise(routine.weekday, index + 1, next))
              }
              onInvalid={setError}
              onRemove={() => setRemoving(index + 1)}
            />
          ))}
        </tbody>
      </table>

      {routine.exercises.length === 0 ? (
        <p className="support">Sin ejercicios. Escribe el primero debajo.</p>
      ) : null}

      {full ? (
        <p className="form-message">{MAX_ROUTINE_EXERCISES_MESSAGE}</p>
      ) : (
        <form
          className="routine-table__add"
          onSubmit={(event) => {
            event.preventDefault();
            add();
          }}
        >
          <input
            className="settings-form__input"
            aria-label="Nuevo ejercicio"
            placeholder="Nuevo ejercicio"
            value={newName}
            onChange={(event) => setNewName(event.target.value)}
          />
          <button type="submit" className="button button--primary">
            Añadir ejercicio
          </button>
        </form>
      )}

      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : (
        <p className="support" role="status">
          {status}
        </p>
      )}

      {removing !== null ? (
        <DeleteRoutinePopup
          question={`¿Quitar «${routine.exercises[removing - 1]?.name}» de la rutina?`}
          confirmLabel="Quitar ejercicio"
          busy={false}
          error={null}
          onCancel={() => setRemoving(null)}
          onConfirm={() => {
            const position = removing;
            setRemoving(null);
            run(async () => {
              await deleteExercise(routine.weekday, position);
              return getRoutine(routine.weekday);
            });
          }}
        />
      ) : null}
    </div>
  );
}

type RowProps = {
  exercise: RoutineExercise;
  onSave: (exercise: RoutineExercise) => void;
  onInvalid: (message: string) => void;
  onRemove: () => void;
};

function Row({ exercise, onSave, onInvalid, onRemove }: RowProps) {
  const [draft, setDraft] = useState<ExerciseDraft>(() => toDraft(exercise));

  function commit() {
    const result = fromDraft(draft);
    if ("error" in result) {
      onInvalid(result.error);
      return;
    }
    if (JSON.stringify(toDraft(result.exercise)) !== JSON.stringify(toDraft(exercise))) {
      onSave(result.exercise);
    }
  }

  function input(key: keyof ExerciseDraft, label: string, mode: "text" | "numeric" | "decimal") {
    // El nombre salta de línea en vez de cortarse.
    const Field = key === "name" ? "textarea" : "input";
    return (
      <Field
        rows={key === "name" ? 1 : undefined}
        aria-label={label}
        inputMode={mode}
        enterKeyHint="done"
        value={draft[key]}
        onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}
        onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            event.currentTarget.blur();
          }
        }}
      />
    );
  }

  return (
    <tr
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) {
          commit();
        }
      }}
    >
      <td>{input("name", "Ejercicio", "text")}</td>
      {CELLS.map((cell) => (
        <td key={cell.key}>
          {input(cell.key, `${cell.label} de ${exercise.name}`, cell.mode)}
        </td>
      ))}
      <td>
        <button
          type="button"
          className="row-menu__toggle"
          aria-label={`Quitar ${exercise.name}`}
          onClick={onRemove}
        >
          ×
        </button>
      </td>
    </tr>
  );
}
