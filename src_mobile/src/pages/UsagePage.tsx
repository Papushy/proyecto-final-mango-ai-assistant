import { useCallback, useEffect, useState } from "react";
import { formatApiError } from "../api/apiError";
import { listUsage, type UsageList } from "../api/usageClient";

type UsagePageProps = {
  /** La pantalla se actualiza cada vez que se abre. */
  active: boolean;
  serverConfigVersion?: number;
  onStart: () => void;
};

const count = (value: number) =>
  value.toLocaleString("es-ES", { useGrouping: true });

const when = (iso: string) =>
  new Date(iso).toLocaleString("es-ES", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });

const hour = (iso: string) =>
  new Date(iso).toLocaleTimeString("es-ES", {
    hour: "2-digit",
    minute: "2-digit",
  });

export function UsagePage({
  active,
  serverConfigVersion = 0,
  onStart,
}: UsagePageProps) {
  const [usage, setUsage] = useState<UsageList | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setUsage(await listUsage());
    } catch (err) {
      setUsage(null);
      setError(formatApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (active) {
      void load();
    }
  }, [active, load, serverConfigVersion]);

  return (
    <section className="screen" aria-labelledby="usage-heading">
      <header className="screen-header">
        <h1 id="usage-heading">Consumo de tokens</h1>
      </header>

      {loading && !usage ? (
        <p className="support" aria-live="polite">
          Cargando consumo…
        </p>
      ) : null}
      {error ? (
        <p className="form-message form-message--error" role="alert">
          {error}
        </p>
      ) : null}

      {usage && usage.total.calls === 0 ? (
        <>
          <p>Aquí verás los tokens que gasta cada conversación.</p>
          <button type="button" className="button button--primary" onClick={onStart}>
            Ir a la conversación
          </button>
        </>
      ) : usage ? (
        <>
          <div>
            <p className="usage-total">{count(usage.total.total_tokens)}</p>
            <p className="support">tokens en total</p>
          </div>
          <dl className="columns">
            <div>
              <dt className="support">Entrada</dt>
              <dd>{count(usage.total.prompt_tokens)}</dd>
            </div>
            <div>
              <dt className="support">Salida</dt>
              <dd>{count(usage.total.completion_tokens)}</dd>
            </div>
            <div>
              <dt className="support">Llamadas</dt>
              <dd>{count(usage.total.calls)}</dd>
            </div>
          </dl>

          <div className="stack">
            <h2>Por conversación</h2>
            <ul className="rows">
              {usage.chats.map((chat) => (
                <li key={chat.chat_id} className="row">
                  <span className="exercise__text">
                    <span className="exercise__name">
                      {when(chat.updated_at)}
                    </span>
                    <span className="support">
                      {hour(chat.updated_at)}, {count(chat.calls)}{" "}
                      {chat.calls === 1 ? "llamada" : "llamadas"}
                    </span>
                  </span>
                  <span className="figure">{count(chat.total_tokens)}</span>
                </li>
              ))}
            </ul>
          </div>
        </>
      ) : null}

      <button
        type="button"
        className="button button--text"
        onClick={() => void load()}
        disabled={loading}
      >
        Recargar consumo
      </button>
    </section>
  );
}
