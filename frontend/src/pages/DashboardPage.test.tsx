import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../auth/AuthContext";
import { fakeAuthClient, jsonResponse, validUser } from "../test/fakes";
import { DashboardPage } from "./DashboardPage";

function renderDashboard(client: ReturnType<typeof fakeAuthClient>) {
  return render(
    <AuthProvider client={client}>
      <DashboardPage apiBaseUrl="http://api.test" />
    </AuthProvider>,
  );
}

describe("DashboardPage", () => {
  it("lädt das Profil mit dem Token und zeigt Rollen in Deutsch", async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ subject: "u-7", roles: ["admin", "auditor"] }));
    vi.stubGlobal("fetch", fetchMock);
    const client = fakeAuthClient(validUser({ accessToken: "tok-7" }));

    renderDashboard(client);

    expect(await screen.findByText("Administration")).toBeTruthy();
    expect(screen.getByText("Auditor (nur lesen)")).toBeTruthy();
    expect(screen.getByText("u-7")).toBeTruthy();
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer tok-7");
  });

  it("zeigt die Meldung der API, wenn der Token abgelehnt wird", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        jsonResponse({ detail: "Die Anmeldung ist ungültig oder abgelaufen." }, 401),
      ),
    );

    renderDashboard(fakeAuthClient(validUser()));

    expect((await screen.findByRole("alert")).textContent).toContain(
      "Die Anmeldung ist ungültig oder abgelaufen.",
    );
  });

  it("meldet ohne gültigen Token, dass die Sitzung abgelaufen ist", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    renderDashboard(fakeAuthClient(null));

    expect((await screen.findByRole("alert")).textContent).toContain("Die Sitzung ist abgelaufen");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("meldet ab über den Client", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse({ subject: "u", roles: [] })));
    const client = fakeAuthClient(validUser());
    renderDashboard(client);
    await screen.findByText("u");

    await userEvent.click(screen.getByRole("button", { name: "Abmelden" }));

    expect(client.signoutRedirect).toHaveBeenCalledTimes(1);
  });
});
