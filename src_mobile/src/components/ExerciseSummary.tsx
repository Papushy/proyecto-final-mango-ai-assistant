import type { RoutineExercise } from "../api/routinesClient";

/** El peso es el dato grande; lo que no está anotado no se muestra. */
export function ExerciseSummary({ exercise }: { exercise: RoutineExercise }) {
  const volume = [
    exercise.sets != null ? `${exercise.sets} series` : null,
    exercise.reps != null ? `${exercise.reps} repeticiones` : null,
  ]
    .filter(Boolean)
    .join(", ");
  const weight =
    exercise.weight_kg != null
      ? `${exercise.weight_kg.toLocaleString("es-ES")} kg`
      : null;
  return (
    <>
      <span className="exercise__text">
        <span className="exercise__name">{exercise.name}</span>
        <span className="support">{volume}</span>
      </span>
      <span className="figure">{weight}</span>
    </>
  );
}
