import {
  TELEMETRY_CONSENT_HINT,
  TELEMETRY_CONSENT_LABEL,
} from "../../lib/legalCopy";

type ConsentSettingsProps = {
  telemetry: boolean;
  /** Con el consentimiento del chat dado se puede retirar. */
  canWithdraw: boolean;
  onTelemetry: (granted: boolean) => void;
  onWithdraw: () => void;
};

export function ConsentSettings({
  telemetry,
  canWithdraw,
  onTelemetry,
  onWithdraw,
}: ConsentSettingsProps) {
  return (
    <>
      <label className="chat-consent__checkbox">
        <input
          type="checkbox"
          checked={telemetry}
          onChange={(e) => onTelemetry(e.target.checked)}
        />
        <span>{TELEMETRY_CONSENT_LABEL}</span>
      </label>
      <p className="support">{TELEMETRY_CONSENT_HINT}</p>
      {canWithdraw ? (
        <>
          <p className="support">Consentimiento activo para esta conversación.</p>
          <button
            type="button"
            className="button button--text button--danger"
            onClick={onWithdraw}
          >
            Retirar consentimiento
          </button>
        </>
      ) : null}
    </>
  );
}
