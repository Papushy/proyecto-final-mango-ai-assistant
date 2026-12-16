import { useState } from "react";
import type { ChatFlow } from "../api/chatClient";
import { FLOW_TITLES, canContinueFlow } from "../lib/chatFlow";
import { weekdayLabel } from "../lib/weekdays";

type ChatFlowPanelProps = {
  flow: ChatFlow;
  busy: boolean;
  onContinue: (day: string) => void;
  onDecide: (accept: boolean) => void;
  onExit: () => void;
};

export function ChatFlowPanel({
  flow,
  busy,
  onContinue,
  onDecide,
  onExit,
}: ChatFlowPanelProps) {
  const [day, setDay] = useState("");
  const asksYesNo = flow.step === "review" || flow.step === "offer";
  return (
    <section className="chat-flow" aria-label={FLOW_TITLES[flow.intent]}>
      <p className="chat-flow__title">
        {FLOW_TITLES[flow.intent]}
        {flow.day ? ` · ${weekdayLabel(flow.day)}` : ""}
      </p>
      {flow.step === "confirm" && flow.days?.length ? (
        <label className="settings-form">
          <span className="settings-form__label">Día de la rutina</span>
          <select
            className="settings-form__input"
            value={day}
            onChange={(event) => setDay(event.target.value)}
          >
            <option value="">Elige un día…</option>
            {flow.days.map((value) => (
              <option key={value} value={value}>
                {weekdayLabel(value)}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      <div className="button-row">
        {flow.step === "confirm" ? (
          <button
            type="button"
            className="button button--primary"
            disabled={busy || !canContinueFlow(flow, day)}
            onClick={() => onContinue(day)}
          >
            Continuar
          </button>
        ) : null}
        {asksYesNo ? (
          <>
            <button
              type="button"
              className="button button--primary"
              disabled={busy}
              onClick={() => onDecide(true)}
            >
              {flow.step === "offer" ? "Dejarlo fijo" : "Aplicar cambio"}
            </button>
            <button
              type="button"
              className="button button--text"
              disabled={busy}
              onClick={() => onDecide(false)}
            >
              {flow.step === "offer" ? "No dejarlo fijo" : "No aplicarlo"}
            </button>
          </>
        ) : null}
        <button
          type="button"
          className="button button--text"
          disabled={busy && asksYesNo}
          onClick={onExit}
        >
          Salir
        </button>
      </div>
    </section>
  );
}
