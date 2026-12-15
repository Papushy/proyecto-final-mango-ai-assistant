export type RoutineViewState =
  | { kind: "list" }
  | { kind: "create"; weekday: string }
  | { kind: "edit"; weekday: string };

export const MISSING_EDITED_ROUTINE_MESSAGE =
  "La rutina ya no está en el servidor configurado.";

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
