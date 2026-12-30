import { useEffect, useState } from "react";

import { listHints, type Hint, type HintFilter } from "../api/hints";
import { useAuth } from "../auth/AuthContext";
import { formatTime, hintTypeLabel, statusLabel } from "../hints/format";
import { de } from "../i18n/de";
import { messageOf } from "./messages";

export function HintsPage({ apiBaseUrl }: { readonly apiBaseUrl: string }) {
  const { getAccessToken } = useAuth();
  const [filter, setFilter] = useState<HintFilter>("offen");
  const [hints, setHints] = useState<readonly Hint[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      const token = await getAccessToken();
      if (!token) return;
      try {
        const items = await listHints(apiBaseUrl, token, filter);
        if (active) {
          setHints(items);
          setError(null);
        }
      } catch (caught) {
        if (active) setError(messageOf(caught, de.hints.loadError));
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [apiBaseUrl, filter, getAccessToken]);

  return (
    <main className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-6 p-6">
      <header className="flex flex-col gap-2">
        <a href="/" className="text-sm text-blue-700 underline dark:text-blue-300">
          {de.hints.back}
        </a>
        <h1 className="text-2xl font-semibold">{de.hints.heading}</h1>
        <p className="text-sm text-slate-700 dark:text-slate-300">{de.hints.intro}</p>
      </header>

      <div role="group" aria-label={de.hints.heading} className="flex gap-2">
        {(["offen", "alle"] as const).map((value) => (
          <button
            key={value}
            type="button"
            aria-pressed={filter === value}
            onClick={() => setFilter(value)}
            className="rounded-md border border-slate-400 px-3 py-2 text-sm aria-pressed:bg-slate-900 aria-pressed:text-white focus-visible:outline-2 focus-visible:outline-blue-600 dark:border-slate-500 dark:aria-pressed:bg-slate-100 dark:aria-pressed:text-slate-900"
          >
            {value === "offen" ? de.hints.filterOpen : de.hints.filterAll}
          </button>
        ))}
      </div>

      {error ? (
        <p role="alert" className="rounded-md border border-red-300 p-4">
          {error}
        </p>
      ) : null}
      {hints === null && !error ? <p role="status">{de.hints.loading}</p> : null}
      {hints !== null && hints.length === 0 ? <p>{de.hints.empty}</p> : null}

      {hints !== null && hints.length > 0 ? (
        <ul className="flex flex-col gap-3">
          {hints.map((hint) => (
            <li
              key={hint.id}
              className="flex flex-col gap-1 rounded-md border border-slate-300 p-4 dark:border-slate-600"
            >
              <p className="font-medium">{hintTypeLabel(hint.hint_type)}</p>
              <p className="text-sm text-slate-700 dark:text-slate-300">
                {hint.camera_name} · {de.hints.zone} {hint.zone_key} · {formatTime(hint.occurred_at)}
              </p>
              <p className="text-sm">{statusLabel(hint.status)}</p>
              <a
                href={`/hinweise/${hint.id}`}
                className="self-start text-sm text-blue-700 underline dark:text-blue-300"
              >
                {de.hints.open}
                <span className="sr-only"> {hint.camera_name}, {formatTime(hint.occurred_at)}</span>
              </a>
            </li>
          ))}
        </ul>
      ) : null}
    </main>
  );
}
