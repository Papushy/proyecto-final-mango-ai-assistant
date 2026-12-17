import { FormEvent, useState } from "react";
import type { RoutineExercise } from "../../api/routinesClient";
import {
  fromDraft,
  toDraft,
  type ExerciseDraft,
} from "../../lib/exerciseDraft";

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
  const [draft, setDraft] = useState(() => toDraft(initial));
  const [localError, setLocalError] = useState<string | null>(null);
  const { name, sets, reps, weight } = draft;
  const set = (key: keyof ExerciseDraft) => (value: string) =>
    setDraft((previous) => ({ ...previous, [key]: value }));
  const setName = set("name");
  const setSets = set("sets");
  const setReps = set("reps");
  const setWeight = set("weight");

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setLocalError(null);
    const result = fromDraft(draft);
    if ("error" in result) {
      setLocalError(result.error);
      return;
    }
    await onSubmit(result.exercise);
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