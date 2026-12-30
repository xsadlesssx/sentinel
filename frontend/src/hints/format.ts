import type { HintStatus } from "../api/hints";
import { de } from "../i18n/de";

/** Anzeigetext für einen Hinweistyp. Keine Aussage über Schuld oder Absicht (CLAUDE.md Regel 9). */
export function hintTypeLabel(hintType: string): string {
  const labels: Readonly<Record<string, string>> = de.hintTypes;
  return labels[hintType] ?? de.hintTypes.unbekannt;
}

export function statusLabel(status: HintStatus): string {
  return de.hintStatus[status];
}

export function formatTime(iso: string): string {
  return new Intl.DateTimeFormat("de-DE", {
    dateStyle: "short",
    timeStyle: "medium",
    timeZone: "Europe/Berlin",
  }).format(new Date(iso));
}

export function formatDuration(ms: number): string {
  return `${(ms / 1000).toFixed(1).replace(".", ",")} s`;
}
