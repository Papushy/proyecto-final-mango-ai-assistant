export const WEEKDAYS = [
  "lunes",
  "martes",
  "miercoles",
  "jueves",
  "viernes",
  "sabado",
  "domingo",
] as const;

export type Weekday = (typeof WEEKDAYS)[number];

const DISPLAY: Record<Weekday, string> = {
  lunes: "Lunes",
  martes: "Martes",
  miercoles: "Miércoles",
  jueves: "Jueves",
  viernes: "Viernes",
  sabado: "Sábado",
  domingo: "Domingo",
};

export function weekdayLabel(weekday: string): string {
  return DISPLAY[weekday as Weekday] ?? weekday;
}

export function weekdaySortIndex(weekday: string): number {
  const index = WEEKDAYS.indexOf(weekday as Weekday);
  return index === -1 ? 99 : index;
}