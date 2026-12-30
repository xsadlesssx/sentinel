import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../auth/AuthContext";
import { fakeAuthClient, jsonResponse, validUser } from "../test/fakes";
import { KamerasPage } from "./KamerasPage";

afterEach(() => {
  vi.unstubAllGlobals();
});

function renderPage() {
  return render(
    <AuthProvider client={fakeAuthClient(validUser({ accessToken: "tok" }))}>
      <KamerasPage apiBaseUrl="http://api.test" />
    </AuthProvider>,
  );
}

describe("KamerasPage", () => {
  it("zeigt den Zustand jeder Kamera in Klartext", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse([
          {
            kamera: "Eingang",
            geraet: "Edge 1",
            zustand: "verbunden",
            letzter_kontakt: "2026-12-30T09:00:03+00:00",
          },
          {
            kamera: "Lager",
            geraet: "Edge 2",
            zustand: "keine_verbindung",
            letzter_kontakt: "2026-12-30T08:00:00+00:00",
          },
        ]),
      ),
    );
    renderPage();

    expect(await screen.findByText("Eingang")).toBeTruthy();
    expect(screen.getByText("Lager")).toBeTruthy();
    expect(screen.getByText("Verbunden")).toBeTruthy();
    expect(screen.getByText("Keine Verbindung, bitte prüfen")).toBeTruthy();
  });

  it("zeigt bei einem Gerät ohne Kontakt, dass es nie verbunden war", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse([
          { kamera: "Flur", geraet: "Edge 3", zustand: "nie_verbunden", letzter_kontakt: null },
        ]),
      ),
    );
    renderPage();

    expect(await screen.findByText("Noch nie verbunden")).toBeTruthy();
    expect(screen.queryByText(/Letzter Kontakt/)).toBeNull();
  });

  it("zeigt eine Fehlermeldung, wenn die Liste nicht geladen werden kann", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({ detail: "Keine Berechtigung." }, 403)),
    );
    renderPage();

    expect((await screen.findByRole("alert")).textContent).toContain("Keine Berechtigung.");
  });

  it("enthält keine verbotenen Begriffe", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse([
          { kamera: "Eingang", geraet: "Edge 1", zustand: "stoerung", letzter_kontakt: null },
        ]),
      ),
    );
    const { container } = renderPage();
    await screen.findByText("Eingang");
    const text = container.textContent ?? "";
    for (const word of ["Überführung", "Täter", "Dieb"]) {
      expect(text).not.toContain(word);
    }
  });
});
