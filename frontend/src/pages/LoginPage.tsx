import { useState } from "react";

import { de } from "../i18n/de";

export function LoginPage({ onLogin }: { readonly onLogin: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function handleLogin() {
    setBusy(true);
    setFailed(false);
    try {
      await onLogin();
    } catch {
      setFailed(true);
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-6 p-6">
      <header>
        <p className="text-sm font-medium text-slate-600 dark:text-slate-400">{de.appName}</p>
        <h1 className="text-2xl font-semibold">{de.login.heading}</h1>
      </header>
      <p className="text-base">{de.login.intro}</p>
      <button
        type="button"
        onClick={handleLogin}
        disabled={busy}
        className="rounded-md bg-blue-700 px-4 py-3 text-base font-medium text-white hover:bg-blue-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 disabled:opacity-60"
      >
        {de.login.button}
      </button>
      {failed ? (
        <p role="alert" className="text-sm text-red-700 dark:text-red-400">
          {de.callback.failed}
        </p>
      ) : null}
      <p className="text-sm text-slate-600 dark:text-slate-400">{de.login.note}</p>
    </main>
  );
}
