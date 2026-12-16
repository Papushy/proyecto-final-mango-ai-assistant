import { useEffect, useRef } from "react";

type DeleteRoutinePopupProps = {
  question: string;
  busy: boolean;
  error: string | null;
  onConfirm: () => void;
  onCancel: () => void;
  confirmLabel?: string;
};

export function DeleteRoutinePopup({
  question,
  busy,
  error,
  onConfirm,
  onCancel,
  confirmLabel = "Eliminar rutina",
}: DeleteRoutinePopupProps) {
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      className="popup"
      aria-labelledby="delete-routine-question"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) {
          onCancel();
        }
      }}
    >
      <p id="delete-routine-question" className="popup__question">
        {question}
      </p>
      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}
      <div className="button-row">
        <button
          type="button"
          className="button button--danger-fill"
          disabled={busy}
          onClick={onConfirm}
        >
          {confirmLabel}
        </button>
        <button
          type="button"
          className="button button--text"
          disabled={busy}
          onClick={onCancel}
          autoFocus
        >
          Cancelar
        </button>
      </div>
    </dialog>
  );
}
