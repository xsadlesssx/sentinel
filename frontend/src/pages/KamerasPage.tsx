import { useEffect, useState } from "react";

import { getKameraStatus, type KameraStatus } from "../api/kameras";
import { useAuth } from "../auth/AuthContext";
import { formatTime } from "../hints/format";
import { de } from "../i18n/de";
import { messageOf } from "./messages";

export function KamerasPage({ apiBaseUrl }: { readonly apiBaseUrl: string }) {
  const { getAccessToken } = useAuth();
  const [status, setStatus] = useState<readonly KameraStatus[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      const token = await getAccessToken();
      if (!token) return;
      try {
        const items = await getKameraStatus(apiBaseUrl, token);
        if (active) {
          setStatus(items);
          setError(null);
        }
      } catch (caught) {
        if (active) setError(messageOf(caught, de.kameras.loadError));
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [apiBaseUrl, getAccessToken]);

  return (
    <main className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-6 p-6">
      <header className="flex flex-col gap-2">
        <a href="/" className="text-sm text-blue-700 underline dark:text-blue-300">
          {de.kameras.back}
        </a>
        <h1 className="text-2xl font-semibold">{de.kameras.heading}</h1>
        <p className="text-sm text-slate-700 dark:text-slate-300">{de.kameras.intro}</p>
      </header>

      {error ? (
        <p role="alert" className="rounded-md border border-red-300 p-4">
          {error}
        </p>
      ) : null}
      {status === null && !error ? <p role="status">{de.kameras.loading}</p> : null}
      {status !== null && status.length === 0 ? <p>{de.kameras.empty}</p> : null}

      {status !== null && status.length > 0 ? (
        <ul className="flex flex-col gap-3">
          {status.map((item) => (
            <li
              key={`${item.kamera}-${item.geraet}`}
              className="flex flex-col gap-1 rounded-md border border-slate-300 p-4 dark:border-slate-600"
            >
              <p className="font-medium">
                {item.kamera} <span className="text-sm font-normal text-slate-600 dark:text-slate-400">({item.geraet})</span>
              </p>
              <p className="text-sm">{de.kameras.zustand[item.zustand]}</p>
              {item.letzter_kontakt ? (
                <p className="text-sm text-slate-700 dark:text-slate-300">
                  {de.kameras.lastContact}: {formatTime(item.letzter_kontakt)}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
    </main>
  );
}
