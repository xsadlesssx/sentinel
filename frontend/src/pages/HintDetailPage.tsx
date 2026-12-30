import { useEffect, useState, type FormEvent } from "react";

import {
  downloadClip,
  downloadClipPreview,
  getHint,
  getKatalog,
  reviewHint,
  type Decision,
  type Hint,
  type Katalog,
} from "../api/hints";
import { useAuth } from "../auth/AuthContext";
import { formatDuration, formatTime, hintTypeLabel, statusLabel } from "../hints/format";
import { de } from "../i18n/de";
import { messageOf } from "./messages";

export function HintDetailPage({
  apiBaseUrl,
  hintId,
}: {
  readonly apiBaseUrl: string;
  readonly hintId: string;
}) {
  const { getAccessToken } = useAuth();
  const [hint, setHint] = useState<Hint | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [decision, setDecision] = useState<Decision | null>(null);
  const [note, setNote] = useState("");
  const [saved, setSaved] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [katalog, setKatalog] = useState<Katalog | null>(null);
  const [katalogFehler, setKatalogFehler] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewFehler, setPreviewFehler] = useState(false);
  const [previewBusy, setPreviewBusy] = useState(false);

  useEffect(() => {
    let active = true;
    async function load() {
      const token = await getAccessToken();
      if (!token) return;
      try {
        const item = await getHint(apiBaseUrl, token, hintId);
        if (active) setHint(item);
      } catch (caught) {
        if (active) setError(messageOf(caught, de.hints.notFound));
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [apiBaseUrl, hintId, getAccessToken]);

  useEffect(() => {
    let active = true;
    async function loadCatalog() {
      const token = await getAccessToken();
      if (!token) return;
      try {
        const item = await getKatalog(apiBaseUrl, token);
        if (active) setKatalog(item);
      } catch {
        if (active) setKatalogFehler(true);
      }
    }
    void loadCatalog();
    return () => {
      active = false;
    };
  }, [apiBaseUrl, getAccessToken]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  async function onPreviewClick() {
    const token = await getAccessToken();
    if (!token || !hint) return;
    setPreviewBusy(true);
    try {
      const blob = await downloadClipPreview(apiBaseUrl, token, hint.id);
      setPreviewUrl(URL.createObjectURL(blob));
      setPreviewFehler(false);
    } catch {
      setPreviewFehler(true);
    } finally {
      setPreviewBusy(false);
    }
  }

  async function onClipClick() {
    const token = await getAccessToken();
    if (!token || !hint) return;
    try {
      const blob = await downloadClip(apiBaseUrl, token, hint.id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `hinweis-${hint.id}.ts`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (caught) {
      setError(messageOf(caught, de.hints.clipMissing));
    }
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!hint || decision === null) return;
    const token = await getAccessToken();
    if (!token) return;
    setBusy(true);
    try {
      const updated = await reviewHint(apiBaseUrl, token, hint.id, decision, note);
      setHint(updated);
      setError(null);
      setSaved(de.hints.saved);
    } catch (caught) {
      setError(messageOf(caught, de.hints.alreadyReviewed));
    } finally {
      setBusy(false);
    }
  }

  if (error && !hint) {
    return (
      <main className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-4 p-6">
        <a href="/hinweise" className="text-sm text-blue-700 underline dark:text-blue-300">
          {de.hints.back}
        </a>
        <p role="alert" className="rounded-md border border-red-300 p-4">
          {error}
        </p>
      </main>
    );
  }
  if (!hint) {
    return (
      <main className="p-6">
        <p role="status">{de.hints.loading}</p>
      </main>
    );
  }

  const reviewed = hint.status !== "offen";

  return (
    <main className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-6 p-6">
      <a href="/hinweise" className="text-sm text-blue-700 underline dark:text-blue-300">
        {de.hints.back}
      </a>
      <header className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold">{hintTypeLabel(hint.hint_type)}</h1>
        <p className="text-sm text-slate-700 dark:text-slate-300">{de.hints.reviewIntro}</p>
      </header>

      <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-2 text-sm">
        <dt className="font-medium">{de.hints.camera}</dt>
        <dd>{hint.camera_name}</dd>
        <dt className="font-medium">{de.hints.zone}</dt>
        <dd>{hint.zone_key}</dd>
        <dt className="font-medium">{de.hints.time}</dt>
        <dd>{formatTime(hint.occurred_at)}</dd>
        <dt className="font-medium">{de.hints.duration}</dt>
        <dd>{formatDuration(hint.duration_ms)}</dd>
        <dt className="font-medium">{de.hints.status}</dt>
        <dd>{statusLabel(hint.status)}</dd>
        {hint.reviewed_at ? (
          <>
            <dt className="font-medium">{de.hints.reviewedAt}</dt>
            <dd>{formatTime(hint.reviewed_at)}</dd>
          </>
        ) : null}
        {hint.review_note ? (
          <>
            <dt className="font-medium">{de.hints.note}</dt>
            <dd>{hint.review_note}</dd>
          </>
        ) : null}
      </dl>

      {katalog ? <KatalogAbschnitt katalog={katalog} hintType={hint.hint_type} /> : null}
      {katalogFehler ? (
        <p role="status" className="text-sm text-slate-700 dark:text-slate-300">
          {de.hints.katalogFehler}
        </p>
      ) : null}

      <figure className="flex flex-col gap-2" aria-label={de.hints.sceneHeading}>
        <figcaption className="font-medium">{de.hints.sceneHeading}</figcaption>
        {hint.overlay.length > 0 ? (
          <svg
            viewBox="0 0 1 1"
            preserveAspectRatio="none"
            role="img"
            aria-label={de.hints.sceneText}
            className="aspect-video w-full rounded-md border border-slate-300 bg-slate-100 dark:border-slate-600 dark:bg-slate-900"
          >
            {hint.overlay.map((box, index) => (
              <rect
                key={index}
                x={box.x}
                y={box.y}
                width={box.w}
                height={box.h}
                fill="none"
                stroke="#dc2626"
                strokeWidth={0.01}
              />
            ))}
          </svg>
        ) : (
          <p className="text-sm">{de.hints.noScene}</p>
        )}
        <p className="text-sm text-slate-700 dark:text-slate-300">{de.hints.sceneText}</p>
      </figure>

      <section aria-labelledby="clip" className="flex flex-col gap-2">
        <h2 id="clip" className="font-semibold">
          {de.hints.clipDownload}
        </h2>
        {hint.has_clip ? (
          <>
            <button
              type="button"
              onClick={() => void onClipClick()}
              className="self-start rounded-md border border-slate-400 px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-blue-600"
            >
              {de.hints.clipDownload}
            </button>
            <p className="text-sm text-slate-700 dark:text-slate-300">{de.hints.clipHint}</p>
            <div className="flex flex-col gap-2">
              <h3 className="text-sm font-medium">{de.hints.previewHeading}</h3>
              <p className="text-sm text-slate-700 dark:text-slate-300">{de.hints.previewHint}</p>
              {previewUrl ? (
                <video
                  controls
                  src={previewUrl}
                  aria-label={de.hints.previewHeading}
                  className="w-full rounded-md border border-slate-300 bg-black dark:border-slate-600"
                />
              ) : (
                <button
                  type="button"
                  disabled={previewBusy}
                  onClick={() => void onPreviewClick()}
                  className="self-start rounded-md border border-slate-400 px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-blue-600"
                >
                  {previewBusy ? de.hints.previewBusy : de.hints.previewButton}
                </button>
              )}
              {previewFehler ? (
                <p role="alert" className="text-sm">
                  {de.hints.previewFehler}
                </p>
              ) : null}
            </div>
          </>
        ) : (
          <p className="text-sm">{de.hints.clipMissing}</p>
        )}
      </section>

      {reviewed ? null : (
        <form onSubmit={(event) => void onSubmit(event)} className="flex flex-col gap-4">
          <fieldset className="flex flex-col gap-2">
            <legend className="font-semibold">{de.hints.reviewHeading}</legend>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="decision"
                value="bestaetigt"
                checked={decision === "bestaetigt"}
                onChange={() => setDecision("bestaetigt")}
              />
              {de.hints.confirm}
            </label>
            <label className="flex items-center gap-2">
              <input
                type="radio"
                name="decision"
                value="verworfen"
                checked={decision === "verworfen"}
                onChange={() => setDecision("verworfen")}
              />
              {de.hints.dismiss}
            </label>
          </fieldset>
          <label className="flex flex-col gap-1 text-sm">
            {de.hints.noteLabel}
            <textarea
              name="note"
              maxLength={500}
              rows={3}
              value={note}
              onChange={(event) => setNote(event.target.value)}
              className="rounded-md border border-slate-400 p-2 dark:bg-slate-800"
            />
          </label>
          <button
            type="submit"
            disabled={decision === null || busy}
            className="self-start rounded-md bg-slate-900 px-4 py-2 text-white disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-blue-600 dark:bg-slate-100 dark:text-slate-900"
          >
            {de.hints.submit}
          </button>
        </form>
      )}

      {saved ? (
        <p role="status" className="text-sm">
          {saved}
        </p>
      ) : null}
      {error && hint ? (
        <p role="alert" className="rounded-md border border-red-300 p-4">
          {error}
        </p>
      ) : null}
    </main>
  );
}

function KatalogAbschnitt({
  katalog,
  hintType,
}: {
  readonly katalog: Katalog;
  readonly hintType: string;
}) {
  const typ = katalog.typen.find((item) => item.schluessel === hintType);
  return (
    <section aria-labelledby="katalog-heading" className="flex flex-col gap-3">
      <h2 id="katalog-heading" className="font-semibold">
        {de.hints.katalogHeading}
      </h2>
      {typ ? (
        <>
          <p className="text-sm">{typ.beschreibung}</p>
          <h3 className="text-sm font-medium">{de.hints.katalogNichtBedeutet}</h3>
          <ul className="list-disc pl-5 text-sm">
            {typ.bedeutet_nicht.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
          <h3 className="text-sm font-medium">{de.hints.katalogPruefen}</h3>
          <ul className="list-disc pl-5 text-sm">
            {typ.pruefhinweise.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </>
      ) : (
        <p className="text-sm">{de.hints.katalogUnbekannt}</p>
      )}
      <h3 className="text-sm font-medium">{de.hints.katalogRegeln}</h3>
      <ul className="list-disc pl-5 text-sm">
        {katalog.regeln.map((rule) => (
          <li key={rule}>{rule}</li>
        ))}
      </ul>
    </section>
  );
}
