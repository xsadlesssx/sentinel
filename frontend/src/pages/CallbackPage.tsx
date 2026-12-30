import { useEffect, useRef, useState } from "react";

import { de } from "../i18n/de";

/**
 * Nimmt die Rückkehr von Keycloak entgegen. Die Ref verhindert einen zweiten Tausch des Codes,
 * den StrictMode in der Entwicklung sonst auslösen würde. Ein Code kann nur einmal benutzt werden.
 */
export function CallbackPage({
  completeLogin,
}: {
  readonly completeLogin: () => Promise<void>;
}) {
  const started = useRef(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    completeLogin()
      .then(() => {
        // Adresszeile bereinigen (Code und State entfernen). Danach lädt die Übersicht den Token.
        window.location.replace("/");
      })
      .catch(() => setFailed(true));
  }, [completeLogin]);

  if (failed) {
    return (
      <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-4 p-6">
        <p role="alert">{de.callback.failed}</p>
        <a
          href="/"
          className="text-blue-700 underline focus-visible:outline-2 focus-visible:outline-blue-600 dark:text-blue-300"
        >
          {de.callback.retry}
        </a>
      </main>
    );
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-md items-center justify-center p-6">
      <p role="status">{de.callback.working}</p>
    </main>
  );
}
