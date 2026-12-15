export type RoutineViewState =
  | { kind: "list" }
  | { kind: "create"; weekday: string }
  | { kind: "edit"; weekday: string };

export const MISSING_EDITED_ROUTINE_MESSAGE =
  "La rutina ya no está en el servidor configurado.";

export const UNSAVED_WEEKDAY_MESSAGE =
  "Guarda primero el cambio de día con «Guardar nombre y día».";

export const MAX_ROUTINE_EXERCISES = 20;

export const MAX_ROUTINE_EXERCISES_MESSAGE =
  `La rutina admite como mucho ${MAX_ROUTINE_EXERCISES} ejercicios.`;

export function isEditWeekdayUnsaved(
  mode: "create" | "edit",
  persistedWeekday: string | undefined,
  selectedWeekday: string,
): boolean {
  return (
    mode === "edit" &&
    persistedWeekday != null &&
    selectedWeekday !== persistedWeekday
  );
}

export function reconcileRoutineView(
  view: RoutineViewState,
  routines: { weekday: string }[],
): { view: RoutineViewState; lostEdit: boolean } {
  if (
    view.kind === "edit" &&
    !routines.some((routine) => routine.weekday === view.weekday)
  ) {
    return { view: { kind: "list" }, lostEdit: true };
  }
  return { view, lostEdit: false };
}
