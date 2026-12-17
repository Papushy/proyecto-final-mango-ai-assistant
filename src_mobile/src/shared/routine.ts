/** Tipos de las rutinas que usan todas las capas. */

export type RoutineExercise = {
  name: string;
  sets: number | null;
  reps: number | null;
  weight_kg: number | null;
};

export type Routine = {
  weekday: string;
  name: string;
  exercises: RoutineExercise[];
};
