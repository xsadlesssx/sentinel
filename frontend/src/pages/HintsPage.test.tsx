import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../auth/AuthContext";
import { fakeAuthClient, jsonResponse, validUser } from "../test/fakes";
import { HintsPage } from "./HintsPage";

const item = {
  id: "5f0c1e2a-9b7d-4c1e-8a22-3f6d1b0e7c11",
  camera_name: "Eingang",
  zone_key: "links",
  hint_type: "auffaellige_bewegung",
  occurred_at: "2026-12-30T09:00:03+00:00",
  duration_ms: 1200,
  overlay: [],
  status: "offen",
  reviewed_at: null,
  review_note: null,
  has_clip: true,
};

afterEach(() => {
  vi.unstubAllGlobals();
});

function renderPage() {
  return render(
    <AuthProvider client={fakeAuthClient(validUser({ accessToken: "tok" }))}>
      <HintsPage apiBaseUrl="http://api.test" />
    </AuthProvider>,
  );
}

describe("HintsPage", () => {
  it("listet offene Hinweise mit Kamera, Zone und Status", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse([item])));
    renderPage();

    expect(await screen.findByText(/Eingang · Zone links/)).toBeTruthy();
    expect(screen.getByText("Offen, bitte prüfen")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Prüfen/ }).getAttribute("href")).toBe(
      `/hinweise/${item.id}`,
    );
  });

  it("wechselt den Filter und lädt erneut", async () => {
    const fetchMock = vi.fn(async () => jsonResponse([]));
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    renderPage();

    expect(await screen.findByText("Keine Hinweise in dieser Auswahl.")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Alle" }));
    const last = fetchMock.mock.calls.at(-1) as unknown as [string];
    expect(last[0]).toBe("http://api.test/api/v1/hints?status=alle");
  });

  it("zeigt keine verbotenen Begriffe auf der Seite", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse([item])));
    const { container } = renderPage();
    await screen.findByRole("link", { name: /Prüfen/ });
    const text = container.textContent ?? "";
    for (const word of ["Überführung", "Täter", "Dieb"]) {
      expect(text).not.toContain(word);
    }
  });
});
