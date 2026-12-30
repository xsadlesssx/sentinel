import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../auth/AuthContext";
import { de } from "../i18n/de";
import { fakeAuthClient, jsonResponse, validUser } from "../test/fakes";
import { HintDetailPage } from "./HintDetailPage";

const ID = "5f0c1e2a-9b7d-4c1e-8a22-3f6d1b0e7c11";
const baseHint = {
  id: ID,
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
const katalog = {
  version: "1",
  regeln: ["Ein Hinweis ist kein Befund."],
  typen: [
    {
      schluessel: "auffaellige_bewegung",
      bezeichnung: "Hinweis auf auffällige Bewegung, bitte prüfen",
      beschreibung: "Eine Veränderung im Bild wurde gemessen.",
      bedeutet_nicht: ["Es ist kein Nachweis für ein Fehlverhalten."],
      pruefhinweise: ["Den Clip nur öffnen, wenn die Prüfung es erfordert."],
    },
  ],
};

/** Antwortet nach Adressende. So bleibt die Zuordnung unabhängig von der Reihenfolge. */
function routedFetch(routes: Record<string, () => Response>) {
  return vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    for (const [ending, respond] of Object.entries(routes)) {
      if (url.endsWith(ending)) return respond();
    }
    throw new Error(`Unerwarteter Aufruf: ${url}`);
  });
}

function renderPage() {
  return render(
    <AuthProvider client={fakeAuthClient(validUser({ accessToken: "tok" }))}>
      <HintDetailPage apiBaseUrl="http://api.test" hintId={ID} />
    </AuthProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("HintDetailPage", () => {
  it("zeigt den Hinweis mit neutralem Text und die schematische Lage", async () => {
    vi.stubGlobal(
      "fetch",
      routedFetch({
        [`/api/v1/hints/${ID}`]: () => jsonResponse(baseHint),
        "/api/v1/wissenskatalog": () => jsonResponse(katalog),
      }),
    );
    const { container } = renderPage();

    expect(await screen.findByRole("heading", { level: 1 })).toBeTruthy();
    expect(screen.getByText("Hinweis auf auffällige Bewegung, bitte prüfen")).toBeTruthy();
    expect(container.querySelectorAll("svg rect")).toHaveLength(1);
    expect(
      screen.getByRole("button", { name: "Entscheidung speichern" }).hasAttribute("disabled"),
    ).toBe(true);
  });

  it("zeigt die Einordnung des Hinweistyps mit dem, was der Hinweis nicht bedeutet", async () => {
    vi.stubGlobal(
      "fetch",
      routedFetch({
        [`/api/v1/hints/${ID}`]: () => jsonResponse(baseHint),
        "/api/v1/wissenskatalog": () => jsonResponse(katalog),
      }),
    );
    renderPage();

    expect(await screen.findByRole("heading", { name: de.hints.katalogHeading })).toBeTruthy();
    expect(screen.getByText("Eine Veränderung im Bild wurde gemessen.")).toBeTruthy();
    expect(screen.getByText("Es ist kein Nachweis für ein Fehlverhalten.")).toBeTruthy();
    expect(screen.getByText("Ein Hinweis ist kein Befund.")).toBeTruthy();
  });

  it("sagt bei einem unbekannten Hinweistyp, dass es keinen Eintrag gibt", async () => {
    vi.stubGlobal(
      "fetch",
      routedFetch({
        [`/api/v1/hints/${ID}`]: () => jsonResponse({ ...baseHint, hint_type: "unbekannt" }),
        "/api/v1/wissenskatalog": () => jsonResponse(katalog),
      }),
    );
    renderPage();

    expect(await screen.findByText(de.hints.katalogUnbekannt)).toBeTruthy();
  });

  it("zeigt einen Fehler für den Katalog, der Hinweis bleibt aber sichtbar", async () => {
    vi.stubGlobal(
      "fetch",
      routedFetch({
        [`/api/v1/hints/${ID}`]: () => jsonResponse(baseHint),
        "/api/v1/wissenskatalog": () => jsonResponse({ detail: "kaputt" }, 500),
      }),
    );
    renderPage();

    expect(await screen.findByText(de.hints.katalogFehler)).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 })).toBeTruthy();
  });

  it("speichert erst nach Auswahl einer Entscheidung durch einen Menschen", async () => {
    let current: Record<string, unknown> = baseHint;
    const fetchMock = routedFetch({
      [`/api/v1/hints/${ID}/review`]: () =>
        jsonResponse({
          ...baseHint,
          status: "verworfen",
          reviewed_at: "2026-12-30T09:05:00+00:00",
          review_note: "kein Anlass",
        }),
      [`/api/v1/hints/${ID}`]: () => jsonResponse(current),
      "/api/v1/wissenskatalog": () => jsonResponse(katalog),
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    renderPage();

    await screen.findByRole("heading", { level: 1 });
    await user.click(screen.getByRole("radio", { name: "Hinweis verwerfen" }));
    await user.type(screen.getByRole("textbox"), "kein Anlass");
    await user.click(screen.getByRole("button", { name: "Entscheidung speichern" }));

    expect(await screen.findByText(de.hints.saved)).toBeTruthy();
    current = { ...baseHint, status: "verworfen" };
    const calls = fetchMock.mock.calls as unknown as [string, RequestInit | undefined][];
    const reviewCall = calls.find(([url]) => url.endsWith(`/api/v1/hints/${ID}/review`));
    expect(JSON.parse(String(reviewCall?.[1]?.body))).toEqual({
      decision: "verworfen",
      note: "kein Anlass",
    });
  });

  it("zeigt bei geprüftem Hinweis kein Formular mehr", async () => {
    vi.stubGlobal(
      "fetch",
      routedFetch({
        [`/api/v1/hints/${ID}`]: () =>
          jsonResponse({
            ...baseHint,
            status: "bestaetigt",
            reviewed_at: "2026-12-30T09:05:00+00:00",
          }),
        "/api/v1/wissenskatalog": () => jsonResponse(katalog),
      }),
    );
    renderPage();

    await waitFor(() => expect(screen.getByText("Von einem Menschen bestätigt")).toBeTruthy());
    expect(screen.queryByRole("button", { name: "Entscheidung speichern" })).toBeNull();
  });

  it("lädt die Vorschau erst auf Klick und zeigt sie als Video", async () => {
    URL.createObjectURL = vi.fn(() => "blob:vorschau");
    URL.revokeObjectURL = vi.fn();
    vi.stubGlobal(
      "fetch",
      routedFetch({
        [`/api/v1/hints/${ID}/clip?format=mp4`]: () =>
          new Response(new Uint8Array([0, 0, 0, 8]), {
            status: 200,
            headers: { "content-type": "video/mp4" },
          }),
        [`/api/v1/hints/${ID}`]: () => jsonResponse(baseHint),
        "/api/v1/wissenskatalog": () => jsonResponse(katalog),
      }),
    );
    const user = userEvent.setup();
    const { container } = renderPage();

    await user.click(await screen.findByRole("button", { name: de.hints.previewButton }));
    await waitFor(() =>
      expect(container.querySelector("video")?.getAttribute("src")).toBe("blob:vorschau"),
    );
  });

  it("zeigt einen Hinweis, wenn die Vorschau nicht eingerichtet ist", async () => {
    vi.stubGlobal(
      "fetch",
      routedFetch({
        [`/api/v1/hints/${ID}/clip?format=mp4`]: () =>
          jsonResponse({ detail: "Die Vorschau ist nicht eingerichtet." }, 503),
        [`/api/v1/hints/${ID}`]: () => jsonResponse(baseHint),
        "/api/v1/wissenskatalog": () => jsonResponse(katalog),
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(await screen.findByRole("button", { name: de.hints.previewButton }));
    expect(await screen.findByText(de.hints.previewFehler)).toBeTruthy();
  });

  it("zeigt keinen Clip-Knopf, wenn kein Clip vorliegt", async () => {
    vi.stubGlobal(
      "fetch",
      routedFetch({
        [`/api/v1/hints/${ID}`]: () => jsonResponse({ ...baseHint, has_clip: false }),
        "/api/v1/wissenskatalog": () => jsonResponse(katalog),
      }),
    );
    renderPage();

    expect(await screen.findByText("Für diesen Hinweis gibt es keinen Clip.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Clip herunterladen" })).toBeNull();
  });
});
