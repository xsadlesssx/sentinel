import { useEffect, useState, type FormEvent } from "react";

import { exportAudit, getSettings, saveSettings, type Settings } from "../api/hints";
import { fetchMe } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { de } from "../i18n/de";
import { messageOf } from "./messages";

const EDITORS = new Set(["admin", "owner"]);
const EXPORTERS = new Set(["auditor", "admin", "owner"]);

export function DatenschutzPage({ apiBaseUrl }: { readonly apiBaseUrl: string }) {
  const { getAccessToken } = useAuth();
  const [settings, setSettings] = useState<Settings | null>(null);
  const [roles, setRoles] = useState<readonly string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      const token = await getAccessToken();
      if (!token) return;
      try {
        const [loaded, me] = await Promise.all([
          getSettings(apiBaseUrl, token),
          fetchMe(apiBaseUrl, token),
        ]);
        if (active) {
          setSettings(loaded);
          setRoles(me.roles);
        }
      } catch (caught) {
        if (active) setError(messageOf(caught, de.datenschutz.loadError));
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [apiBaseUrl, getAccessToken]);

  const canEdit = roles.some((role) => EDITORS.has(role));
  const canExport = roles.some((role) => EXPORTERS.has(role));

  async function onSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!settings) return;
    const token = await getAccessToken();
    if (!token) return;
    try {
      setSettings(await saveSettings(apiBaseUrl, token, settings));
      setError(null);
      setStatus(de.datenschutz.saved);
    } catch (caught) {
      setError(messageOf(caught, de.datenschutz.loadError));
    }
  }

  async function onExport() {
    const token = await getAccessToken();
    if (!token) return;
    try {
      const blob = await exportAudit(apiBaseUrl, token);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "audit-export.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch (caught) {
      setError(messageOf(caught, de.datenschutz.loadError));
    }
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-6 p-6">
      <a href="/" className="text-sm text-blue-700 underline dark:text-blue-300">
        {de.hints.back}
      </a>
      <header className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold">{de.datenschutz.heading}</h1>
        <p className="text-sm text-slate-700 dark:text-slate-300">{de.datenschutz.intro}</p>
      </header>

      {error ? (
        <p role="alert" className="rounded-md border border-red-300 p-4">
          {error}
        </p>
      ) : null}

      {settings ? (
        <form onSubmit={(event) => void onSave(event)} className="flex flex-col gap-4">
          <label className="flex flex-col gap-1">
            <span className="font-medium">{de.datenschutz.retention}</span>
            <span className="text-sm text-slate-700 dark:text-slate-300">{de.datenschutz.retentionHint}</span>
            <input
              type="number"
              min={1}
              max={365}
              required
              disabled={!canEdit}
              value={settings.retention_days}
              onChange={(event) =>
                setSettings({ ...settings, retention_days: Number(event.target.value) })
              }
              className="w-32 rounded-md border border-slate-400 p-2 dark:bg-slate-800"
            />
          </label>
          <label className="flex items-start gap-2">
            <input
              type="checkbox"
              disabled={!canEdit}
              checked={settings.training_allowed}
              onChange={(event) =>
                setSettings({ ...settings, training_allowed: event.target.checked })
              }
              className="mt-1"
            />
            <span>
              <span className="font-medium">{de.datenschutz.training}</span>
              <span className="block text-sm text-slate-700 dark:text-slate-300">
                {de.datenschutz.trainingHint}
              </span>
            </span>
          </label>
          {canEdit ? (
            <button
              type="submit"
              className="self-start rounded-md bg-slate-900 px-4 py-2 text-white focus-visible:outline-2 focus-visible:outline-blue-600 dark:bg-slate-100 dark:text-slate-900"
            >
              {de.datenschutz.save}
            </button>
          ) : (
            <p className="text-sm">{de.datenschutz.readOnly}</p>
          )}
          {status ? <p role="status" className="text-sm">{status}</p> : null}
        </form>
      ) : null}

      {canExport ? (
        <section aria-labelledby="export" className="flex flex-col gap-2">
          <h2 id="export" className="text-lg font-semibold">
            {de.datenschutz.exportHeading}
          </h2>
          <p className="text-sm text-slate-700 dark:text-slate-300">{de.datenschutz.exportText}</p>
          <button
            type="button"
            onClick={() => void onExport()}
            className="self-start rounded-md border border-slate-400 px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-blue-600"
          >
            {de.datenschutz.export}
          </button>
        </section>
      ) : null}
    </main>
  );
}
