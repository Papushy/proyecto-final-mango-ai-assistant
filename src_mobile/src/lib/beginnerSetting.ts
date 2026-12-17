import { settingsStore } from "./settingsStore";

const BEGINNER_KEY = "beginner";
const listeners = new Set<(value: boolean) => void>();

/** Avisa cuando el ajuste cambia desde otra pantalla. */
export function onBeginnerChange(listener: (value: boolean) => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Pregunta antes de pedir una rutina de un nivel que contradice el ajuste. */
export function contradictsBeginner(beginner: boolean, level: string): boolean {
  return beginner && level !== "principiante";
}

/** Sin elegir, el usuario no es principiante. */
export async function isBeginner(): Promise<boolean> {
  const store = await settingsStore();
  return (await store.get<boolean>(BEGINNER_KEY)) === true;
}

export async function setBeginner(value: boolean): Promise<void> {
  const store = await settingsStore();
  await store.set(BEGINNER_KEY, value);
  await store.save();
  listeners.forEach((listener) => listener(value));
}
