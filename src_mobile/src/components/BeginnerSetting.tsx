import { useEffect, useState } from "react";
import {
  isBeginner,
  onBeginnerChange,
  setBeginner,
} from "../lib/beginnerSetting";

export function BeginnerSetting() {
  const [checked, setChecked] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void isBeginner()
      .then(setChecked)
      .catch(() => setError("No se pudo leer tu nivel."));
    return onBeginnerChange(setChecked);
  }, []);

  async function change(value: boolean) {
    setError(null);
    setChecked(value);
    try {
      await setBeginner(value);
    } catch {
      setChecked(!value);
      setError("No se pudo guardar tu nivel.");
    }
  }

  return (
    <details className="disclosure">
      <summary>Mi nivel</summary>
      <label className="multi-select__option">
        <input
          type="checkbox"
          checked={checked}
          onChange={(event) => void change(event.target.checked)}
        />
        Soy principiante
      </label>
      <p className="support">
        Con esta opción, el asistente puede proponer series, repeticiones y un
        peso orientativo sin que se lo pidas.
      </p>
      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}
    </details>
  );
}
