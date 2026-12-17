import type { FormEvent } from "react";

type ChatComposerProps = {
  draft: string;
  sending: boolean;
  inputDisabled: boolean;
  sendDisabled: boolean;
  onDraft: (draft: string) => void;
  onSend: (event: FormEvent) => void;
};

export function ChatComposer({
  draft,
  sending,
  inputDisabled,
  sendDisabled,
  onDraft,
  onSend,
}: ChatComposerProps) {
  return (
    <form className="chat-composer" onSubmit={onSend}>
      <label className="visually-hidden" htmlFor="chat-input">
        Mensaje
      </label>
      <textarea
        id="chat-input"
        className="chat-composer__input"
        rows={1}
        value={draft}
        onChange={(e) => onDraft(e.target.value)}
        placeholder="Escribe tu mensaje…"
        disabled={inputDisabled}
      />
      <button
        type="submit"
        className="button button--text"
        disabled={sendDisabled}
      >
        {sending ? "Enviando…" : "Enviar"}
      </button>
    </form>
  );
}
