import { useRef, useState } from "react";
import type { Routine, RoutineExercise } from "../../shared/routine";
import {
  deleteExercise,
  editExercise,
  getRoutine,
  saveExercise,
  saveRoutine,
} from "../../api/routinesClient";
import {
  MAX_ROUTINE_EXERCISES,
  MAX_ROUTINE_EXERCISES_MESSAGE,
} from "../../lib/routineView";
import { DeleteRoutinePopup } from "../DeleteRoutinePopup";
import { CELLS } from "./cells";
import { ExerciseRow } from "./ExerciseRow";
import { useSaveQueue } from "./useSaveQueue";

type RoutineTableProps = {
  routine: Routine;
  /** Falso en un día sin rutina: la primera fila que se guarda la crea. */
  exists: boolean;
  onChanged: (routine: Routine) => void;
};

/** La hoja del cuaderno: cada fila se guarda al salir de ella. */
export function RoutineTable({ routine, exists, onChanged }: RoutineTableProps) {
  // Filas añadidas con «+» que todavía no están guardadas.
  const [drafts, setDrafts] = useState<number[]>([]);
  const [removing, setRemoving] = useState<number | null>(null);
  const created = useRef(exists);
  const nextDraft = useRef(0);
  const { run, status, error, setError } = useSaveQueue(onChanged);
  const full =
    routine.exercises.length + drafts.length >= MAX_ROUTINE_EXERCISES;

  function removeDraft(id: number) {
    setDrafts((current) => current.filter((draft) => draft !== id));
  }

  async function saveDraft(id: number, exercise: RoutineExercise) {
    const saved = await run(async () => {
      if (created.current) {
        return saveExercise(routine.weekday, exercise);
      }
      const fresh = await saveRoutine(routine.weekday, {
        // Sin día en el nombre: la rutina se puede mover o duplicar.
        name: "Mi rutina",
        exercises: [exercise],
      });
      created.current = true;
      return fresh;
    });
    if (saved) {
      removeDraft(id);
    }
    return saved;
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
            <ExerciseRow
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
          {drafts.map((id) => (
            <ExerciseRow
              key={`draft-${id}`}
              onSave={(next) => saveDraft(id, next)}
              onInvalid={setError}
              onRemove={() => {
                setError(null);
                removeDraft(id);
              }}
            />
          ))}
        </tbody>
      </table>

      {full ? (
        <p className="form-message">{MAX_ROUTINE_EXERCISES_MESSAGE}</p>
      ) : (
        <button
          type="button"
          className="button routine-table__add"
          aria-label="Añadir ejercicio"
          onClick={() => {
            nextDraft.current += 1;
            const id = nextDraft.current;
            setDrafts((current) => [...current, id]);
          }}
        >
          +
        </button>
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
