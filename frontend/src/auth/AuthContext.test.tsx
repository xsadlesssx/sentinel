import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { fakeAuthClient, validUser } from "../test/fakes";
import { AuthProvider, useAuth } from "./AuthContext";

function Probe() {
  const { state, login, completeLogin } = useAuth();
  return (
    <>
      <p>{state.status}</p>
      <button type="button" onClick={() => void login()}>
        anmelden
      </button>
      <button type="button" onClick={() => void completeLogin()}>
        abschliessen
      </button>
    </>
  );
}

describe("AuthProvider", () => {
  it("ist anonym, wenn kein Nutzer gespeichert ist", async () => {
    const client = fakeAuthClient(null);

    render(
      <AuthProvider client={client}>
        <Probe />
      </AuthProvider>,
    );

    expect(await screen.findByText("anonymous")).toBeTruthy();
  });

  it("ist angemeldet, wenn ein gültiger Nutzer gespeichert ist", async () => {
    const client = fakeAuthClient(validUser());

    render(
      <AuthProvider client={client}>
        <Probe />
      </AuthProvider>,
    );

    expect(await screen.findByText("authenticated")).toBeTruthy();
  });

  it("behandelt einen abgelaufenen Nutzer als anonym", async () => {
    const client = fakeAuthClient(validUser({ expired: true }));

    render(
      <AuthProvider client={client}>
        <Probe />
      </AuthProvider>,
    );

    expect(await screen.findByText("anonymous")).toBeTruthy();
  });

  it("startet die Anmeldung über den Client", async () => {
    const client = fakeAuthClient(null);
    render(
      <AuthProvider client={client}>
        <Probe />
      </AuthProvider>,
    );
    await screen.findByText("anonymous");

    await userEvent.click(screen.getByRole("button", { name: "anmelden" }));

    expect(client.signinRedirect).toHaveBeenCalledTimes(1);
  });

  it("schließt die Anmeldung ab und wird danach angemeldet", async () => {
    const client = fakeAuthClient(null);
    client.getUser.mockResolvedValueOnce(null).mockResolvedValue(validUser());
    render(
      <AuthProvider client={client}>
        <Probe />
      </AuthProvider>,
    );
    await screen.findByText("anonymous");

    await userEvent.click(screen.getByRole("button", { name: "abschliessen" }));

    expect(client.signinRedirectCallback).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.getByText("authenticated")).toBeTruthy());
  });
});
