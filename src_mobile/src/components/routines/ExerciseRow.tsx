import { useRef, useState } from "react";
import type { RoutineExercise } from "../../shared/routine";
import { fromDraft, toDraft, type ExerciseDraft } from "../../lib/exerciseDraft";
import { CELLS } from "./cells";
import { TrashIcon } from "./TrashIcon";

type RowProps = {
  /** Sin ejercicio, es una fila nueva y vacía. */
  exercise?: RoutineExercise;
  onSave: (exercise: RoutineExercise) => Promise<boolean>;
  onInvalid: (message: string) => void;
  onRemove: () => void;
};

export function ExerciseRow({ exercise, onSave, onInvalid, onRemove }: RowProps) {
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
