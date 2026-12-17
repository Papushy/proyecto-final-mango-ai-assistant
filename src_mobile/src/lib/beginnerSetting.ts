import { settingsStore } from "./settingsStore";

const BEGINNER_KEY = "beginner";

/** Sin elegir, el usuario no es principiante. */
export async function isBeginner(): Promise<boolean> {
  const store = await settingsStore();
  return (await store.get<boolean>(BEGINNER_KEY)) === true;
}

export async function setBeginner(value: boolean): Promise<void> {
  const store = await settingsStore();
  await store.set(BEGINNER_KEY, value);
  await store.save();
}
