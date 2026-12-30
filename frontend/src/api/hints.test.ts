import { describe, expect, it, vi } from "vitest";

import { ApiError } from "./client";
import {
  downloadClip,
  downloadClipPreview,
  exportAudit,
  getKatalog,
  getSettings,
  listHints,
  parseHint,
  parseKatalog,
  reviewHint,
  saveSettings,
} from "./hints";
import { jsonResponse } from "../test/fakes";

const hint = {
  id: "5f0c1e2a-9b7d-4c1e-8a22-3f6d1b0e7c11",
  camera_name: "Eingang",
  zone_key: "links",
  hint_type: "auffaellige_bewegung",
  occurred_at: "2026-12-30T09:00:03+00:00",
  duration_ms: 1200,
  overlay: [{ x: 0.1, y: 0.2, w: 0.1, h: 0.2 }],
  status: "offen",
  reviewed_at: null,
  review_note: null,
  has_clip: true,
};

describe("listHints", () => {
  it("sendet den Filter und das Token", async () => {
    const fetchMock = vi.fn(async () => jsonResponse([hint]));
    const items = await listHints("http://api.test", "tok", "offen", fetchMock);
    expect(items).toHaveLength(1);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://api.test/api/v1/hints?status=offen");
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer tok");
    expect(init.credentials).toBe("omit");
  });

  it("lehnt eine unerwartete Antwort ab statt falscher Daten anzuzeigen", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ kein: "array" }));
    await expect(listHints("http://api.test", "tok", "alle", fetchMock)).rejects.toBeInstanceOf(ApiError);
  });
});

describe("parseHint", () => {
  it("lehnt Antworten mit fehlenden Feldern ab", () => {
    expect(() => parseHint({ ...hint, status: "unbekannt" })).toThrow(ApiError);
    expect(() => parseHint({ ...hint, overlay: [{ x: "1" }] })).toThrow(ApiError);
  });
});

describe("reviewHint", () => {
  it("sendet die Entscheidung und eine getrimmte Notiz", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ ...hint, status: "bestaetigt", reviewed_at: "2026-12-30T09:05:00+00:00" }));
    const updated = await reviewHint("http://api.test", "tok", hint.id, "bestaetigt", "  geprüft  ", fetchMock);
    expect(updated.status).toBe("bestaetigt");
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ decision: "bestaetigt", note: "geprüft" });
    expect(init.method).toBe("POST");
  });

  it("zeigt die Meldung der Zentrale bei bereits geprüften Hinweisen", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ detail: "Der Hinweis wurde bereits geprüft." }, 409));
    await expect(
      reviewHint("http://api.test", "tok", hint.id, "verworfen", null, fetchMock),
    ).rejects.toThrow("Der Hinweis wurde bereits geprüft.");
  });
});

describe("Clip und Export", () => {
  it("lädt den Clip als Binärdaten", async () => {
    const fetchMock = vi.fn(async () => new Response(new Uint8Array([0x47, 0x40]), { status: 200 }));
    const blob = await downloadClip("http://api.test", "tok", hint.id, fetchMock);
    expect(blob.size).toBe(2);
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(new Headers(init.headers).get("Accept")).toBe("video/mp2t");
  });

  it("exportiert das Audit-Log als CSV", async () => {
    const fetchMock = vi.fn(async () => new Response("id,aktion\n1,hint.reviewed\n", { status: 200 }));
    const blob = await exportAudit("http://api.test", "tok", fetchMock);
    expect(await blob.text()).toContain("hint.reviewed");
  });
});

describe("Datenschutz-Einstellungen", () => {
  it("liest die Einstellungen und prüft die Form", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ retention_days: 30, training_allowed: false }));
    expect(await getSettings("http://api.test", "tok", fetchMock)).toEqual({
      retention_days: 30,
      training_allowed: false,
    });
    const broken = vi.fn(async () => jsonResponse({ retention_days: "dreißig" }));
    await expect(getSettings("http://api.test", "tok", broken)).rejects.toBeInstanceOf(ApiError);
  });

  it("speichert mit PUT und JSON", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ retention_days: 14, training_allowed: true }));
    await saveSettings("http://api.test", "tok", { retention_days: 14, training_allowed: true }, fetchMock);
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(init.method).toBe("PUT");
    expect(new Headers(init.headers).get("Content-Type")).toBe("application/json");
  });
});

const katalogFixture = {
  version: "1",
  regeln: ["Ein Hinweis ist kein Befund."],
  typen: [
    {
      schluessel: "auffaellige_bewegung",
      bezeichnung: "Hinweis",
      beschreibung: "Beschreibung",
      bedeutet_nicht: ["Kein Nachweis."],
      pruefhinweise: ["Clip prüfen."],
    },
  ],
};

describe("Wissenskatalog", () => {
  it("lädt den Katalog mit Token", async () => {
    const fetchMock = vi.fn(async () => jsonResponse(katalogFixture));
    const katalog = await getKatalog("http://api.test", "tok", fetchMock);
    expect(katalog.typen[0]?.bedeutet_nicht).toEqual(["Kein Nachweis."]);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://api.test/api/v1/wissenskatalog");
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer tok");
  });

  it("lehnt unvollständige Katalogantworten ab", () => {
    expect(() => parseKatalog({ version: "1", regeln: [], typen: [{ schluessel: "x" }] })).toThrow(
      ApiError,
    );
    expect(() => parseKatalog("kein Objekt")).toThrow(ApiError);
  });
});

describe("Vorschau", () => {
  it("fragt das MP4-Format ab", async () => {
    const fetchMock = vi.fn(async () => new Response(new Uint8Array([1, 2]), { status: 200 }));
    const blob = await downloadClipPreview("http://api.test", "tok", "abc", fetchMock);
    expect(blob.size).toBe(2);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://api.test/api/v1/hints/abc/clip?format=mp4");
    expect(new Headers(init.headers).get("Accept")).toBe("video/mp4");
  });
});
