import { useCallback, useState } from "react";
import { DEFAULT_SERVER_BASE_URL } from "./lib/serverConfig";
import { BottomNav, type AppTab } from "./components/BottomNav";
import { ServerUrlPanel } from "./components/ServerUrlPanel";
import { ConversationPage } from "./pages/ConversationPage";
import { RoutinesPage } from "./pages/RoutinesPage";
import "./styles/theme.css";

function App() {
  const [tab, setTab] = useState<AppTab>("conversation");
  const [serverBaseUrl, setServerBaseUrl] = useState(DEFAULT_SERVER_BASE_URL);
  const [serverConfigVersion, setServerConfigVersion] = useState(0);
  const handleServerSaved = useCallback((url: string) => {
    setServerBaseUrl(url);
    setServerConfigVersion((version) => version + 1);
  }, []);

  return (
    <div className="app-shell">
      <main className="app-shell__main">
        <div className="app-shell__brand">
          <span className="app-shell__logo" aria-hidden />
          <p className="app-shell__title">Mango AI Assistant</p>
        </div>
        {tab === "conversation" ? (
          <ConversationPage serverBaseUrl={serverBaseUrl} />
        ) : (
          <RoutinesPage serverConfigVersion={serverConfigVersion} />
        )}
        <ServerUrlPanel onSaved={handleServerSaved} />
      </main>
      <BottomNav active={tab} onChange={setTab} />
    </div>
  );
}

export default App;