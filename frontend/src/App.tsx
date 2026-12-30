import { useAuth } from "./auth/AuthContext";
import { de } from "./i18n/de";
import { hintIdFor, routeFor } from "./routing";
import { CallbackPage } from "./pages/CallbackPage";
import { KamerasPage } from "./pages/KamerasPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DatenschutzPage } from "./pages/DatenschutzPage";
import { HintDetailPage } from "./pages/HintDetailPage";
import { HintsPage } from "./pages/HintsPage";
import { LoginPage } from "./pages/LoginPage";

/** Wählt die Seite: Rückkehr von Keycloak, Anmeldung oder die geschützten Seiten. */
export function App({ apiBaseUrl }: { readonly apiBaseUrl: string }) {
  const { state, login, completeLogin } = useAuth();
  const pathname = window.location.pathname;
  const route = routeFor(pathname);

  if (route === "callback") {
    return <CallbackPage completeLogin={completeLogin} />;
  }
  if (state.status === "loading") {
    return (
      <main className="flex min-h-dvh items-center justify-center p-6">
        <p role="status">{de.loading}</p>
      </main>
    );
  }
  if (state.status === "anonymous") {
    return <LoginPage onLogin={login} />;
  }
  if (route === "not-found") {
    return (
      <main className="flex min-h-dvh items-center justify-center p-6">
        <p>{de.notFound}</p>
      </main>
    );
  }
  if (route === "hints") {
    return <HintsPage apiBaseUrl={apiBaseUrl} />;
  }
  if (route === "hint-detail") {
    const hintId = hintIdFor(pathname);
    if (hintId) return <HintDetailPage apiBaseUrl={apiBaseUrl} hintId={hintId} />;
  }
  if (route === "datenschutz") {
    return <DatenschutzPage apiBaseUrl={apiBaseUrl} />;
  }
  if (route === "cameras") {
    return <KamerasPage apiBaseUrl={apiBaseUrl} />;
  }
  return <DashboardPage apiBaseUrl={apiBaseUrl} />;
}
