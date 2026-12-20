import { useCallback, useEffect, useState } from "react";
import { getServerBaseUrl } from "./lib/serverConfig";
import { BeginnerSetting } from "./components/BeginnerSetting";
import { NavMenu, type AppTab } from "./components/NavMenu";
import { ServerUrlPanel } from "./components/ServerUrlPanel";
import { ConversationPage } from "./pages/ConversationPage";
import { RoutinesPage } from "./pages/RoutinesPage";
import "./styles/theme.css";

function App() {
  const [tab, setTab] = useState<AppTab>("routines");
  const [serverBaseUrl, setServerBaseUrl] = useState<string | null>(null);
  const [serverConfigVersion, setServerConfigVersion] = useState(0);
  const [routinesVersion, setRoutinesVersion] = useState(0);
  const handleRoutinesChanged = useCallback(() => {
    setRoutinesVersion((version) => version + 1);
  }, []);
  // Al volver a las rutinas se recargan: así no queda nada desfasado.
  const handleTabChange = useCallback((next: AppTab) => {
    setTab(next);
    if (next === "routines") {
      setRoutinesVersion((version) => version + 1);
    }
  }, []);
  const handleServerUrl = useCallback((url: string) => {
    setServerBaseUrl(url);
    setServerConfigVersion((version) => version + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;
    void getServerBaseUrl()
      .then((url) => {
        if (!cancelled) {
          setServerBaseUrl(url);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setServerBaseUrl(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="app-shell">
      <NavMenu active={tab} onChange={handleTabChange} />
      <main className="app-shell__main">
        <div className="app-shell__panel" hidden={tab !== "conversation"}>
          <ConversationPage
            serverBaseUrl={serverBaseUrl ?? undefined}
            onRoutinesChanged={handleRoutinesChanged}
          />
        </div>
        <div className="app-shell__panel" hidden={tab !== "routines"}>
          <RoutinesPage
            serverConfigVersion={serverConfigVersion}
            routinesVersion={routinesVersion}
          />
        </div>
        <div className="app-shell__panel" hidden={tab !== "options"}>
          <section className="screen" aria-labelledby="options-heading">
            <header className="screen-header">
              <h1 id="options-heading">Opciones</h1>
            </header>
            <div className="stack">
              <BeginnerSetting />
              <ServerUrlPanel onSaved={handleServerUrl} />
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}

export default App;