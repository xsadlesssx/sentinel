import { describe, expect, it, vi } from "vitest";

import { jsonResponse } from "../test/fakes";
import { ApiError } from "./client";
import { getKameraStatus, parseKameraStatus } from "./kameras";

const eintrag = {
  kamera: "Eingang",
  geraet: "Edge 1",
  zustand: "verbunden",
  letzter_kontakt: "2026-12-30T09:00:03+00:00",
};

describe("getKameraStatus", () => {
  it("sendet die Anmeldung und liest die Liste", async () => {
    const fetchMock = vi.fn(async () => jsonResponse([eintrag]));
    const items = await getKameraStatus("http://api.test", "tok", fetchMock);

    expect(items).toEqual([eintrag]);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://api.test/api/v1/kameras/status");
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer tok");
  });

  it("meldet eine Ablehnung mit der Meldung der Zentrale", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ detail: "Keine Berechtigung." }, 403));
    const fehler = await getKameraStatus("http://api.test", "tok", fetchMock).catch(
      (caught: unknown) => caught,
    );

    expect(fehler).toBeInstanceOf(ApiError);
    expect((fehler as ApiError).status).toBe(403);
    expect((fehler as ApiError).message).toBe("Keine Berechtigung.");
  });
});

describe("parseKameraStatus", () => {
  it("lehnt unbekannte Zustände ab", () => {
    expect(() => parseKameraStatus([{ ...eintrag, zustand: "kaputt" }])).toThrow(ApiError);
  });

  it("lehnt eine Antwort ohne Liste ab", () => {
    expect(() => parseKameraStatus({})).toThrow(ApiError);
  });

  it("akzeptiert fehlenden Kontakt", () => {
    const [item] = parseKameraStatus([
      { ...eintrag, zustand: "nie_verbunden", letzter_kontakt: null },
    ]);
    expect(item?.letzter_kontakt).toBeNull();
    expect(item?.zustand).toBe("nie_verbunden");
  });
});
