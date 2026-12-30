import { useEffect, useState } from "react";

import { useAuth } from "../auth/AuthContext";
import { fetchMe, type Me } from "../api/client";
import { de, roleLabel } from "../i18n/de";

export function DashboardPage({ apiBaseUrl }: { readonly apiBaseUrl: string }) {
  const { getAccessToken, logout } = useAuth();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    async function load() {
      const token = await getAccessToken();
      if (!token) {
        if (active) setError(de.dashboard.sessionExpired);
        return;
      }
      try {
        const profile = await fetchMe(apiBaseUrl, token);
        if (active) {
          setError(null);
          setMe(profile);
        }
      } catch (caught) {
        if (active) {
          setError(caught instanceof Error ? caught.message : de.dashboard.loadError);
        }
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [apiBaseUrl, getAccessToken, attempt]);

  return (
    <main className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-6 p-6">
      <header className="flex items-center justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-slate-600 dark:text-slate-400">{de.appName}</p>
          <h1 className="text-2xl font-semibold">{de.dashboard.heading}</h1>
        </div>
        <button
          type="button"
          onClick={() => void logout()}
          className="rounded-md border border-slate-400 px-3 py-2 text-sm hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-blue-600 dark:border-slate-500 dark:hover:bg-slate-800"
        >
          {de.dashboard.logout}
        </button>
      </header>

      {error ? (
        <section role="alert" className="flex flex-col gap-3 rounded-md border border-red-300 p-4">
          <p>{error}</p>
          <button
            type="button"
            onClick={() => setAttempt((n) => n + 1)}
            className="self-start rounded-md border border-slate-400 px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-blue-600"
          >
            {de.dashboard.retry}
          </button>
        </section>
      ) : null}

      {me ? (
        <section aria-labelledby="profil" className="flex flex-col gap-3">
          <h2 id="profil" className="text-lg font-semibold">
            {de.dashboard.signedInAs}
          </h2>
          <p className="break-all font-mono text-sm">{me.subject}</p>
          <h3 className="pt-2 font-semibold">{de.dashboard.roles}</h3>
          {me.roles.length === 0 ? (
            <p>{de.dashboard.noRoles}</p>
          ) : (
            <ul className="list-disc pl-6">
              {me.roles.map((role) => (
                <li key={role}>{roleLabel(role)}</li>
              ))}
            </ul>
          )}
        </section>
      ) : null}

      <nav aria-label={de.dashboard.navLabel} className="flex flex-wrap gap-3">
        <a href="/hinweise" className="rounded-md border border-slate-400 px-3 py-2 text-sm text-blue-700 underline dark:text-blue-300">
          {de.dashboard.hintLabel}
        </a>
        <a href="/kameras" className="rounded-md border border-slate-400 px-3 py-2 text-sm text-blue-700 underline dark:text-blue-300">
          {de.dashboard.cameraLabel}
        </a>
        <a href="/datenschutz" className="rounded-md border border-slate-400 px-3 py-2 text-sm text-blue-700 underline dark:text-blue-300">
          {de.dashboard.privacyLabel}
        </a>
      </nav>
    </main>
  );
}
