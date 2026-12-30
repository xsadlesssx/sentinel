/** Aufrufe für Hinweise, Clips, Datenschutz-Einstellungen und Audit-Export. */
import { ApiError, problemMessage, type FetchLike } from "./client";

export type HintStatus = "offen" | "bestaetigt" | "verworfen";
export type HintFilter = HintStatus | "alle";
export type Decision = "bestaetigt" | "verworfen";

export interface Box {
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
}

export interface Hint {
  readonly id: string;
  readonly camera_name: string;
  readonly zone_key: string;
  readonly hint_type: string;
  readonly occurred_at: string;
  readonly duration_ms: number;
  readonly overlay: readonly Box[];
  readonly status: HintStatus;
  readonly reviewed_at: string | null;
  readonly review_note: string | null;
  readonly has_clip: boolean;
}

export interface Settings {
  readonly retention_days: number;
  readonly training_allowed: boolean;
}

const defaultFetch: FetchLike = (input, init) => fetch(input, init);

async function send(
  baseUrl: string,
  accessToken: string,
  path: string,
  init: { method?: string; body?: unknown; accept?: string },
  fetchImpl: FetchLike,
): Promise<Response> {
  const headers: Record<string, string> = {
    Accept: init.accept ?? "application/json",
    Authorization: `Bearer ${accessToken}`,
  };
  if (init.body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetchImpl(`${baseUrl}${path}`, {
    method: init.method ?? "GET",
    headers,
    credentials: "omit",
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
  });
  if (!response.ok) {
    throw new ApiError(response.status, await problemMessage(response));
  }
  return response;
}

function unexpected(): never {
  throw new ApiError(502, "Unerwartete Antwort der Zentrale.");
}

function isBox(value: unknown): value is Box {
  if (typeof value !== "object" || value === null) return false;
  const box = value as Record<string, unknown>;
  return ["x", "y", "w", "h"].every((key) => typeof box[key] === "number");
}

/** Prüft die Form eines Hinweises zur Laufzeit. Unbekannte Form führt zu einem Fehler. */
export function parseHint(value: unknown): Hint {
  if (typeof value !== "object" || value === null) return unexpected();
  const hint = value as Record<string, unknown>;
  const statusOk = hint.status === "offen" || hint.status === "bestaetigt" || hint.status === "verworfen";
  const overlay = Array.isArray(hint.overlay) ? hint.overlay : null;
  if (
    typeof hint.id !== "string" ||
    typeof hint.camera_name !== "string" ||
    typeof hint.zone_key !== "string" ||
    typeof hint.hint_type !== "string" ||
    typeof hint.occurred_at !== "string" ||
    typeof hint.duration_ms !== "number" ||
    !statusOk ||
    overlay === null ||
    !overlay.every(isBox) ||
    typeof hint.has_clip !== "boolean"
  ) {
    return unexpected();
  }
  return {
    id: hint.id,
    camera_name: hint.camera_name,
    zone_key: hint.zone_key,
    hint_type: hint.hint_type,
    occurred_at: hint.occurred_at,
    duration_ms: hint.duration_ms,
    overlay: overlay.map((box) => ({ x: box.x, y: box.y, w: box.w, h: box.h })),
    status: hint.status as HintStatus,
    reviewed_at: typeof hint.reviewed_at === "string" ? hint.reviewed_at : null,
    review_note: typeof hint.review_note === "string" ? hint.review_note : null,
    has_clip: hint.has_clip,
  };
}

export async function listHints(
  baseUrl: string,
  accessToken: string,
  filter: HintFilter,
  fetchImpl: FetchLike = defaultFetch,
): Promise<Hint[]> {
  const response = await send(
    baseUrl,
    accessToken,
    `/api/v1/hints?status=${encodeURIComponent(filter)}`,
    {},
    fetchImpl,
  );
  const body: unknown = await response.json();
  if (!Array.isArray(body)) return unexpected();
  return body.map(parseHint);
}

export async function getHint(
  baseUrl: string,
  accessToken: string,
  id: string,
  fetchImpl: FetchLike = defaultFetch,
): Promise<Hint> {
  const response = await send(baseUrl, accessToken, `/api/v1/hints/${id}`, {}, fetchImpl);
  return parseHint(await response.json());
}

export async function reviewHint(
  baseUrl: string,
  accessToken: string,
  id: string,
  decision: Decision,
  note: string | null,
  fetchImpl: FetchLike = defaultFetch,
): Promise<Hint> {
  const response = await send(
    baseUrl,
    accessToken,
    `/api/v1/hints/${id}/review`,
    { method: "POST", body: { decision, note: note && note.trim() ? note.trim() : null } },
    fetchImpl,
  );
  return parseHint(await response.json());
}

/** Lädt den entschlüsselten Clip (MPEG-TS). Der Abruf steht im Audit-Log. */
export async function downloadClip(
  baseUrl: string,
  accessToken: string,
  id: string,
  fetchImpl: FetchLike = defaultFetch,
): Promise<Blob> {
  const response = await send(
    baseUrl,
    accessToken,
    `/api/v1/hints/${id}/clip`,
    { accept: "video/mp2t" },
    fetchImpl,
  );
  return response.blob();
}

/** Vorschau als MP4. Die Zentrale wandelt den Clip nur um und speichert nichts. */
export async function downloadClipPreview(
  baseUrl: string,
  accessToken: string,
  id: string,
  fetchImpl: FetchLike = defaultFetch,
): Promise<Blob> {
  const response = await send(
    baseUrl,
    accessToken,
    `/api/v1/hints/${id}/clip?format=mp4`,
    { accept: "video/mp4" },
    fetchImpl,
  );
  return response.blob();
}

export async function getSettings(
  baseUrl: string,
  accessToken: string,
  fetchImpl: FetchLike = defaultFetch,
): Promise<Settings> {
  const response = await send(baseUrl, accessToken, "/api/v1/datenschutz/einstellungen", {}, fetchImpl);
  const body = (await response.json()) as Record<string, unknown>;
  if (typeof body.retention_days !== "number" || typeof body.training_allowed !== "boolean") {
    return unexpected();
  }
  return { retention_days: body.retention_days, training_allowed: body.training_allowed };
}

export async function saveSettings(
  baseUrl: string,
  accessToken: string,
  settings: Settings,
  fetchImpl: FetchLike = defaultFetch,
): Promise<Settings> {
  await send(
    baseUrl,
    accessToken,
    "/api/v1/datenschutz/einstellungen",
    { method: "PUT", body: settings },
    fetchImpl,
  );
  return settings;
}

export async function exportAudit(
  baseUrl: string,
  accessToken: string,
  fetchImpl: FetchLike = defaultFetch,
): Promise<Blob> {
  const response = await send(baseUrl, accessToken, "/api/v1/audit/export", { accept: "text/csv" }, fetchImpl);
  return response.blob();
}

export interface KatalogTyp {
  readonly schluessel: string;
  readonly bezeichnung: string;
  readonly beschreibung: string;
  readonly bedeutet_nicht: readonly string[];
  readonly pruefhinweise: readonly string[];
}

export interface Katalog {
  readonly version: string;
  readonly regeln: readonly string[];
  readonly typen: readonly KatalogTyp[];
}

function isStringList(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

/** Prüft die Form des Wissenskatalogs zur Laufzeit. Unbekannte Form führt zu einem Fehler. */
export function parseKatalog(value: unknown): Katalog {
  if (typeof value !== "object" || value === null) unexpected();
  const body = value as Record<string, unknown>;
  if (typeof body.version !== "string" || !isStringList(body.regeln)) unexpected();
  if (!Array.isArray(body.typen)) unexpected();
  const typen = (body.typen as unknown[]).map((item): KatalogTyp => {
    if (typeof item !== "object" || item === null) unexpected();
    const typ = item as Record<string, unknown>;
    if (
      typeof typ.schluessel !== "string" ||
      typeof typ.bezeichnung !== "string" ||
      typeof typ.beschreibung !== "string" ||
      !isStringList(typ.bedeutet_nicht) ||
      !isStringList(typ.pruefhinweise)
    ) {
      unexpected();
    }
    return {
      schluessel: typ.schluessel,
      bezeichnung: typ.bezeichnung,
      beschreibung: typ.beschreibung,
      bedeutet_nicht: typ.bedeutet_nicht,
      pruefhinweise: typ.pruefhinweise,
    };
  });
  return { version: body.version, regeln: body.regeln, typen };
}

export async function getKatalog(
  baseUrl: string,
  accessToken: string,
  fetchImpl: FetchLike = defaultFetch,
): Promise<Katalog> {
  const response = await send(baseUrl, accessToken, "/api/v1/wissenskatalog", {}, fetchImpl);
  const body: unknown = await response.json().catch(unexpected);
  return parseKatalog(body);
}
