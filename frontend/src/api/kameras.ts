/** Kamera-Status für die Betriebsanzeige. Die Zentrale berechnet den Zustand (ADR-0006). */

import { ApiError, problemMessage, type FetchLike } from "./client";

export type KameraZustand = "verbunden" | "stoerung" | "keine_verbindung" | "nie_verbunden";

export interface KameraStatus {
  readonly kamera: string;
  readonly geraet: string;
  readonly zustand: KameraZustand;
  readonly letzter_kontakt: string | null;
}

const ZUSTAENDE: readonly string[] = ["verbunden", "stoerung", "keine_verbindung", "nie_verbunden"];
const UNERWARTET = "Unerwartete Antwort der Zentrale.";

const defaultFetch: FetchLike = (input, init) => fetch(input, init);

export async function getKameraStatus(
  baseUrl: string,
  accessToken: string,
  fetchImpl: FetchLike = defaultFetch,
): Promise<readonly KameraStatus[]> {
  const response = await fetchImpl(`${baseUrl}/api/v1/kameras/status`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    credentials: "omit",
  });
  if (!response.ok) {
    throw new ApiError(response.status, await problemMessage(response));
  }
  return parseKameraStatus(await response.json());
}

/** Prüft die Antwort zur Laufzeit. Unerwartete Form führt zu einem Fehler, nicht zu falschen Daten. */
export function parseKameraStatus(body: unknown): readonly KameraStatus[] {
  if (!Array.isArray(body)) {
    throw new ApiError(502, UNERWARTET);
  }
  return body.map(parseEintrag);
}

function parseEintrag(item: unknown): KameraStatus {
  if (typeof item !== "object" || item === null) {
    throw new ApiError(502, UNERWARTET);
  }
  const { kamera, geraet, zustand, letzter_kontakt } = item as Record<string, unknown>;
  if (typeof kamera !== "string" || typeof geraet !== "string") {
    throw new ApiError(502, UNERWARTET);
  }
  if (typeof zustand !== "string" || !ZUSTAENDE.includes(zustand)) {
    throw new ApiError(502, UNERWARTET);
  }
  const kontakt =
    letzter_kontakt === null || typeof letzter_kontakt === "string" ? letzter_kontakt : undefined;
  if (kontakt === undefined) {
    throw new ApiError(502, UNERWARTET);
  }
  return { kamera, geraet, zustand: zustand as KameraZustand, letzter_kontakt: kontakt };
}
