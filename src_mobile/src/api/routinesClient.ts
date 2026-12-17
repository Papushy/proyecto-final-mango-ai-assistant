import { apiRequest, readJson } from "./http";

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

export type SaveRoutineBody = {
  name: string;
  exercises: RoutineExercise[];
};

export type EditRoutineBody = {
  name: string;
  new_weekday: string;
};

export async function listRoutines(): Promise<Routine[]> {
  const response = await apiRequest("/routines");
  return readJson<Routine[]>(response);
}

export async function getRoutine(weekday: string): Promise<Routine> {
  const response = await apiRequest(
    `/routines/${encodeURIComponent(weekday)}`,
  );
  return readJson<Routine>(response);
}

export async function saveRoutine(
  weekday: string,
  body: SaveRoutineBody,
  replace = false,
): Promise<Routine> {
  const response = await apiRequest(
    `/routines/${encodeURIComponent(weekday)}?replace=${replace ? "true" : "false"}`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  return readJson<Routine>(response);
}

export async function editRoutine(
  weekday: string,
  body: EditRoutineBody,
): Promise<Routine> {
  const response = await apiRequest(
    `/routines/${encodeURIComponent(weekday)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  return readJson<Routine>(response);
}

export async function deleteRoutine(weekday: string): Promise<void> {
  const response = await apiRequest(
    `/routines/${encodeURIComponent(weekday)}`,
    { method: "DELETE" },
  );
  await readJson<void>(response);
}

export async function saveExercise(
  weekday: string,
  exercise: RoutineExercise,
): Promise<Routine> {
  const response = await apiRequest(
    `/routines/${encodeURIComponent(weekday)}/exercises`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(exercise),
    },
  );
  return readJson<Routine>(response);
}

export async function editExercise(
  weekday: string,
  position: number,
  exercise: RoutineExercise,
): Promise<Routine> {
  const response = await apiRequest(
    `/routines/${encodeURIComponent(weekday)}/exercises/${position}`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(exercise),
    },
  );
  return readJson<Routine>(response);
}

export async function deleteExercise(
  weekday: string,
  position: number,
): Promise<void> {
  const response = await apiRequest(
    `/routines/${encodeURIComponent(weekday)}/exercises/${position}`,
    { method: "DELETE" },
  );
  await readJson<void>(response);
}