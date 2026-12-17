import { weekdayLabel } from "./weekdays";

export type RecommendationForm = {
  day: string;
  objective: string;
  equipment: string[];
  level: string;
  muscle_groups: string[];
  injured_muscles: string[];
  injured_joints: string[];
  include_loads: boolean;
};

export type Option = { value: string; label: string };

// Los valores son los del catálogo del servidor.
export const OBJECTIVES: Option[] = [
  { value: "fuerza", label: "Fuerza" },
  { value: "hipertrofia", label: "Hipertrofia" },
  { value: "resistencia", label: "Resistencia" },
  { value: "forma_general", label: "Forma general" },
];

export const LEVELS: Option[] = [
  { value: "principiante", label: "Principiante" },
  { value: "intermedio", label: "Intermedio" },
  { value: "avanzado", label: "Avanzado" },
];

export const EQUIPMENT: Option[] = [
  { value: "peso_corporal", label: "Sin material" },
  { value: "mancuernas", label: "Mancuernas" },
  { value: "barra", label: "Barra" },
  { value: "kettlebell", label: "Kettlebell" },
  { value: "maquina", label: "Máquinas" },
  { value: "polea", label: "Polea" },
  { value: "banda_elastica", label: "Banda elástica" },
];

export const MUSCLE_GROUPS: Option[] = [
  { value: "pecho", label: "Pecho" },
  { value: "espalda", label: "Espalda" },
  { value: "hombros", label: "Hombros" },
  { value: "biceps", label: "Bíceps" },
  { value: "triceps", label: "Tríceps" },
  { value: "antebrazos", label: "Antebrazos" },
  { value: "abdomen", label: "Abdomen" },
  { value: "lumbar", label: "Lumbar" },
  { value: "gluteos", label: "Glúteos" },
  { value: "cuadriceps", label: "Cuádriceps" },
  { value: "isquiotibiales", label: "Isquiotibiales" },
  { value: "aductores", label: "Aductores" },
  { value: "gemelos", label: "Gemelos" },
];

export const JOINTS: Option[] = [
  { value: "hombro", label: "Hombro" },
  { value: "codo", label: "Codo" },
  { value: "muneca", label: "Muñeca" },
  { value: "columna", label: "Columna" },
  { value: "cadera", label: "Cadera" },
  { value: "rodilla", label: "Rodilla" },
  { value: "tobillo", label: "Tobillo" },
];

export const DISCARDED_MESSAGE =
  "He descartado la rutina. No se ha guardado nada.";

export function emptyForm(day = ""): RecommendationForm {
  return {
    day,
    objective: "",
    equipment: [],
    level: "",
    muscle_groups: [],
    injured_muscles: [],
    injured_joints: [],
    include_loads: false,
  };
}

/** Las lesiones son opcionales. */
export function isFormComplete(form: RecommendationForm): boolean {
  return Boolean(
    form.day &&
      form.objective &&
      form.level &&
      form.equipment.length &&
      form.muscle_groups.length,
  );
}

export function toggleValue(values: string[], value: string): string[] {
  return values.includes(value)
    ? values.filter((item) => item !== value)
    : [...values, value];
}

export function savedMessage(name: string, day: string): string {
  return `He guardado la rutina «${name}» el ${weekdayLabel(day).toLowerCase()}.`;
}
