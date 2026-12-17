import { useRef, useState } from "react";
import { formatApiError } from "../../api/apiError";
import type { Routine, RoutineExercise } from "../../api/routinesClient";
import {
  deleteExercise,
  editExercise,
  getRoutine,
  saveExercise,
  saveRoutine,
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
  /** Falso en un día sin rutina: la primera fila que se guarda la crea. */
  exists: boolean;
  onChanged: (routine: Routine) => void;
};

/** La hoja del cuaderno: cada fila se guarda al salir de ella. */
export function RoutineTable({ routine, exists, onChanged }: RoutineTableProps) {
  // Filas añadidas con «+» que todavía no están guardadas.
  const [drafts, setDrafts] = useState<number[]>([]);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [removing, setRemoving] = useState<number | null>(null);
  // Los cambios van en fila para que las posiciones no se crucen.
  const queue = useRef<Promise<unknown>>(Promise.resolve());
  const created = useRef(exists);
  const nextDraft = useRef(0);
  const full =
    routine.exercises.length + drafts.length >= MAX_ROUTINE_EXERCISES;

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
          {drafts.map((id) => (
            <Row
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

type RowProps = {
  /** Sin ejercicio, es una fila nueva y vacía. */
  exercise?: RoutineExercise;
  onSave: (exercise: RoutineExercise) => Promise<boolean>;
  onInvalid: (message: string) => void;
  onRemove: () => void;
};

function Row({ exercise, onSave, onInvalid, onRemove }: RowProps) {
  const [draft, setDraft] = useState<ExerciseDraft>(() => toDraft(exercise));
  // Una fila nueva no se guarda dos veces mientras va al servidor.
  const sending = useRef(false);
  const name = exercise?.name ?? "el ejercicio nuevo";

  function commit() {
    const untouched =
      JSON.stringify(draft) === JSON.stringify(toDraft(exercise));
    if (untouched || sending.current) {
      return;
    }
    const result = fromDraft(draft);
    if ("error" in result) {
      onInvalid(result.error);
      return;
    }
    if (
      JSON.stringify(toDraft(result.exercise)) ===
      JSON.stringify(toDraft(exercise))
    ) {
      return;
    }
    sending.current = !exercise;
    void onSave(result.exercise).then((saved) => {
      if (!saved) {
        sending.current = false;
      }
    });
  }

  function input(key: keyof ExerciseDraft, label: string, mode: "text" | "numeric" | "decimal") {
    // El nombre salta de línea en vez de cortarse.
    const Field = key === "name" ? "textarea" : "input";
    return (
      <Field
        // Al pulsar «+» se escribe directamente en la fila nueva.
        autoFocus={!exercise && key === "name"}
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
          {input(cell.key, `${cell.label} de ${name}`, cell.mode)}
        </td>
      ))}
      <td>
        <button
          type="button"
          className="routine-table__trash"
          aria-label={`Eliminar ${name}`}
          onClick={onRemove}
        >
          <TrashIcon />
        </button>
      </td>
    </tr>
  );
}

function TrashIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="20"
      height="20"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5" />
    </svg>
  );
}
