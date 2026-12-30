import { describe, expect, it } from "vitest";

import { de } from "../i18n/de";
import { formatDuration, formatTime, hintTypeLabel, statusLabel } from "./format";

const FORBIDDEN = ["Überführung", "Täter", "Dieb"];

describe("Anzeigetexte", () => {
  it("verwendet keine verbotenen Begriffe (CLAUDE.md Regel 9)", () => {
    const texts = [
      hintTypeLabel("auffaellige_bewegung"),
      hintTypeLabel("unbekannt"),
      statusLabel("offen"),
      statusLabel("bestaetigt"),
      statusLabel("verworfen"),
      JSON.stringify(de),
    ].join(" ");
    for (const word of FORBIDDEN) {
      expect(texts).not.toContain(word);
    }
  });

  it("beschreibt Hinweise neutral und ohne Schuldzuweisung", () => {
    expect(hintTypeLabel("auffaellige_bewegung")).toBe(
      "Hinweis auf auffällige Bewegung, bitte prüfen",
    );
  });

  it("fällt bei unbekanntem Typ auf den neutralen Text zurück", () => {
    expect(hintTypeLabel("etwas_anderes")).toBe(de.hintTypes.unbekannt);
  });
});

describe("formatTime und formatDuration", () => {
  it("zeigt Zeiten in der Ortszeit Europe/Berlin", () => {
    // 08:00 UTC ist 09:00 in Berlin (Winterzeit).
    expect(formatTime("2026-12-30T08:00:00Z")).toContain("09:00:00");
  });

  it("formatiert Dauern mit Komma", () => {
    expect(formatDuration(1200)).toBe("1,2 s");
    expect(formatDuration(0)).toBe("0,0 s");
  });
});
