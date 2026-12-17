import type { RoutineExercise } from "../api/routinesClient";
import { parsePositiveInteger } from "./exerciseNumbers";

/** Lo escrito en las celdas. Vacío significa sin anotar. */
export type ExerciseDraft = {
  name: string;
  sets: string;
  reps: string;
  weight: string;
};

export function toDraft(exercise?: RoutineExercise): ExerciseDraft {
  return {
    name: exercise?.name ?? "",
    sets: exercise?.sets?.toString() ?? "",
    reps: exercise?.reps?.toString() ?? "",
    weight: exercise?.weight_kg?.toString() ?? "",
  };
}

export function fromDraft(
  draft: ExerciseDraft,
): { exercise: RoutineExercise } | { error: string } {
  const name = draft.name.trim();
  if (!name) {
    return { error: "El nombre del ejercicio es obligatorio." };
  }
  const sets = draft.sets.trim() ? parsePositiveInteger(draft.sets) : null;
  if (draft.sets.trim() && sets === null) {
    return { error: "Las series deben ser un número entero mayor que cero." };
  }
  const reps = draft.reps.trim() ? parsePositiveInteger(draft.reps) : null;
  if (draft.reps.trim() && reps === null) {
    return {
      error: "Las repeticiones deben ser un número entero mayor que cero.",
    };
  }
  const raw = draft.weight.trim().replace(",", ".");
  const weight = raw ? Number(raw) : null;
  if (weight !== null && (!Number.isFinite(weight) || weight < 0)) {
    return { error: "El peso debe ser un número válido (kg)." };
  }
  return { exercise: { name, sets, reps, weight_kg: weight } };
}
