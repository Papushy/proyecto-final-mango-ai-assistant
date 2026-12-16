import { useCallback, useEffect, useState } from "react";
import { getServerBaseUrl } from "./lib/serverConfig";
import { BottomNav, type AppTab } from "./components/BottomNav";
import { ServerUrlPanel } from "./components/ServerUrlPanel";
import { ConversationPage } from "./pages/ConversationPage";
import { RoutinesPage } from "./pages/RoutinesPage";
import "./styles/theme.css";

function App() {
  const [tab, setTab] = useState<AppTab>("conversation");
  const [serverBaseUrl, setServerBaseUrl] = useState<string | null>(null);
  const [serverConfigVersion, setServerConfigVersion] = useState(0);
  const [routinesVersion, setRoutinesVersion] = useState(0);
  const handleRoutinesChanged = useCallback(() => {
    setRoutinesVersion((version) => version + 1);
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
      <main className="app-shell__main">
        <div className="app-shell__brand">
          <span className="app-shell__logo" aria-hidden />
          <p className="app-shell__title">Mango AI Assistant</p>
        </div>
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
        <ServerUrlPanel onSaved={handleServerUrl} />
      </main>
      <BottomNav active={tab} onChange={setTab} />
    </div>
  );
}

export default App;