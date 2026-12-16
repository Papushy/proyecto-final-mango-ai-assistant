import { FormEvent, useState } from "react";
import type { RoutineExercise } from "../../api/routinesClient";
import { parsePositiveInteger } from "../../lib/exerciseNumbers";

type ExerciseFormProps = {
  submitLabel: string;
  initial?: RoutineExercise;
  busy?: boolean;
  onSubmit: (exercise: RoutineExercise) => void | Promise<void>;
  onCancel?: () => void;
  /** Sin relleno cuando otra acción es la principal. */
  secondary?: boolean;
};

export function ExerciseForm({
  submitLabel,
  initial,
  busy = false,
  onSubmit,
  onCancel,
  secondary = false,
}: ExerciseFormProps) {
  const [name, setName] = useState(initial?.name ?? "");
  const [sets, setSets] = useState(String(initial?.sets ?? 3));
  const [reps, setReps] = useState(String(initial?.reps ?? 10));
  const [weight, setWeight] = useState(
    initial?.weight_kg != null ? String(initial.weight_kg) : "",
  );
  const [localError, setLocalError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setLocalError(null);
    const setsN = parsePositiveInteger(sets);
    const repsN = parsePositiveInteger(reps);
    if (!name.trim()) {
      setLocalError("El nombre del ejercicio es obligatorio.");
      return;
    }
    if (setsN == null) {
      setLocalError("Las series deben ser un número entero mayor que cero.");
      return;
    }
    if (repsN == null) {
      setLocalError(
        "Las repeticiones deben ser un número entero mayor que cero.",
      );
      return;
    }
    let weight_kg: number | null = null;
    if (weight.trim()) {
      const w = Number(weight);
      if (!Number.isFinite(w) || w < 0) {
        setLocalError("El peso debe ser un número válido (kg).");
        return;
      }
      weight_kg = w;
    }
    await onSubmit({
      name: name.trim(),
      sets: setsN,
      reps: repsN,
      weight_kg,
    });
  }

  return (
    <form className="exercise-form" onSubmit={handleSubmit}>
      <label className="settings-form__label" htmlFor="exercise-name">
        Ejercicio
      </label>
      <input
        id="exercise-name"
        className="settings-form__input"
        value={name}
        onChange={(e) => setName(e.target.value)}
        disabled={busy}
      />
      <div className="exercise-form__row">
        <div className="exercise-form__field">
          <label className="settings-form__label" htmlFor="exercise-sets">
            Series
          </label>
          <input
            id="exercise-sets"
            className="settings-form__input"
            inputMode="numeric"
            value={sets}
            onChange={(e) => setSets(e.target.value)}
            disabled={busy}
          />
        </div>
        <div className="exercise-form__field">
          <label className="settings-form__label" htmlFor="exercise-reps">
            Repeticiones
          </label>
          <input
            id="exercise-reps"
            className="settings-form__input"
            inputMode="numeric"
            value={reps}
            onChange={(e) => setReps(e.target.value)}
            disabled={busy}
          />
        </div>
        <div className="exercise-form__field">
          <label className="settings-form__label" htmlFor="exercise-weight">
            Peso (kg)
          </label>
          <input
            id="exercise-weight"
            className="settings-form__input"
            inputMode="decimal"
            placeholder="Opcional"
            value={weight}
            onChange={(e) => setWeight(e.target.value)}
            disabled={busy}
          />
        </div>
      </div>
      <div className="button-row">
        {onCancel ? (
          <button
            type="button"
            className="button button--text"
            onClick={onCancel}
            disabled={busy}
          >
            Cancelar
          </button>
        ) : null}
        <button
          type="submit"
          className={`button ${secondary ? "button--text" : "button--primary"}`}
          disabled={busy}
        >
          {submitLabel}
        </button>
      </div>
      {localError ? (
        <p className="form-message form-message--error" role="alert">
          {localError}
        </p>
      ) : null}
    </form>
  );
}