import { useAuth } from "./auth/AuthContext";
import { de } from "./i18n/de";
import { routeFor } from "./routing";
import { CallbackPage } from "./pages/CallbackPage";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";

/** Wählt die Seite: Rückkehr von Keycloak, Anmeldung oder Übersicht. */
export function App({ apiBaseUrl }: { readonly apiBaseUrl: string }) {
  const { state, login, completeLogin } = useAuth();
  const route = routeFor(window.location.pathname);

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
  return <DashboardPage apiBaseUrl={apiBaseUrl} />;
}
