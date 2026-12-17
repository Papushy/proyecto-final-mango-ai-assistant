import { useState } from "react";
import {
  EQUIPMENT,
  JOINTS,
  LEVELS,
  MUSCLE_GROUPS,
  OBJECTIVES,
  emptyForm,
  isFormComplete,
  toggleValue,
  type Option,
  type RecommendationForm,
} from "../lib/recommendation";
import { WEEKDAYS, weekdayLabel } from "../lib/weekdays";

const DAYS: Option[] = WEEKDAYS.map((value) => ({
  value,
  label: weekdayLabel(value),
}));

type RecommendationFormPanelProps = {
  intro: string;
  day?: string;
  busy: boolean;
  onSubmit: (form: RecommendationForm) => void;
  onExit: () => void;
};

export function RecommendationFormPanel({
  intro,
  day,
  busy,
  onSubmit,
  onExit,
}: RecommendationFormPanelProps) {
  const [form, setForm] = useState(() => emptyForm(day));

  function select(label: string, key: "day" | "objective" | "level", options: Option[]) {
    return (
      <label className="settings-form">
        <span className="settings-form__label">{label}</span>
        <select
          className="settings-form__input"
          value={form[key]}
          onChange={(event) => setForm({ ...form, [key]: event.target.value })}
        >
          <option value="">Elige…</option>
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
    );
  }

  function multiSelect(
    label: string,
    key: "equipment" | "muscle_groups" | "injured_muscles" | "injured_joints",
    options: Option[],
  ) {
    const chosen = options
      .filter((option) => form[key].includes(option.value))
      .map((option) => option.label);
    return (
      <div className="settings-form">
        <span className="settings-form__label">{label}</span>
        <details className="multi-select">
          <summary className="settings-form__input">
            {chosen.length ? chosen.join(", ") : "Elige una o varias…"}
          </summary>
          <div className="multi-select__options">
            {options.map((option) => (
              <label key={option.value} className="multi-select__option">
                <input
                  type="checkbox"
                  checked={form[key].includes(option.value)}
                  onChange={() =>
                    setForm({
                      ...form,
                      [key]: toggleValue(form[key], option.value),
                    })
                  }
                />
                {option.label}
              </label>
            ))}
          </div>
        </details>
      </div>
    );
  }

  return (
    <section className="chat-flow" aria-label="Nueva rutina">
      <h2 className="chat-flow__heading">Nueva rutina</h2>
      <p className="message__text">{intro}</p>
      <div className="chat-flow__fields">
        {select("Día", "day", DAYS)}
        {select("Objetivo", "objective", OBJECTIVES)}
        {multiSelect("Material", "equipment", EQUIPMENT)}
        {select("Nivel", "level", LEVELS)}
        {multiSelect("Grupos musculares", "muscle_groups", MUSCLE_GROUPS)}
        <label className="multi-select__option">
          <input
            type="checkbox"
            checked={form.include_loads}
            onChange={(event) =>
              setForm({ ...form, include_loads: event.target.checked })
            }
          />
          Proponer series, repeticiones y peso
        </label>
        <details className="disclosure">
          <summary>Añadir lesiones (opcional)</summary>
          {multiSelect("Músculos lesionados (opcional)", "injured_muscles", MUSCLE_GROUPS)}
          {multiSelect("Articulaciones lesionadas (opcional)", "injured_joints", JOINTS)}
        </details>
      </div>
      {isFormComplete(form) ? null : (
        <p className="support">
          Elige día, objetivo, material, nivel y grupos musculares.
        </p>
      )}
      <div className="button-row">
        <button
          type="button"
          className="button button--primary"
          disabled={busy || !isFormComplete(form)}
          onClick={() => onSubmit(form)}
        >
          {busy ? "Preparando…" : "Recomendar rutina"}
        </button>
        <button type="button" className="button button--text" disabled={busy} onClick={onExit}>
          Salir
        </button>
      </div>
    </section>
  );
}

type RecommendationActionsProps = {
  replaceDay: string | null;
  busy: boolean;
  retryDisabled: boolean;
  onSave: (replace: boolean) => void;
  onDiscard: () => void;
  onRetry: () => void;
  onKeep: () => void;
};

export function RecommendationActions({
  replaceDay,
  busy,
  retryDisabled,
  onSave,
  onDiscard,
  onRetry,
  onKeep,
}: RecommendationActionsProps) {
  return (
    <section className="chat-flow" aria-label="Rutina recomendada">
      <p className="chat-flow__title">
        {replaceDay
          ? `El ${weekdayLabel(replaceDay).toLowerCase()} ya tiene una rutina. ¿La reemplazas?`
          : "¿Guardas esta rutina?"}
      </p>
      <div className="button-row">
        <button
          type="button"
          className="button button--primary"
          disabled={busy}
          onClick={() => onSave(Boolean(replaceDay))}
        >
          {replaceDay ? "Reemplazar rutina" : "Guardar rutina"}
        </button>
        <button
          type="button"
          className="button button--text"
          disabled={busy}
          onClick={replaceDay ? onKeep : onDiscard}
        >
          {replaceDay ? "Conservar la actual" : "Descartar"}
        </button>
        {replaceDay ? null : (
          <button
            type="button"
            className="button button--text"
            disabled={busy || retryDisabled}
            onClick={onRetry}
          >
            Recomiéndame otra
          </button>
        )}
      </div>
    </section>
  );
}
