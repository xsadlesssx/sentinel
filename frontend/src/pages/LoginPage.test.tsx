import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { de } from "../i18n/de";
import { LoginPage } from "./LoginPage";

describe("LoginPage", () => {
  it("startet die Anmeldung mit einem Klick", async () => {
    const onLogin = vi.fn(() => Promise.resolve());
    render(<LoginPage onLogin={onLogin} />);

    await userEvent.click(screen.getByRole("button", { name: de.login.button }));

    expect(onLogin).toHaveBeenCalledTimes(1);
  });

  it("zeigt eine verständliche Fehlermeldung, wenn die Anmeldung nicht startet", async () => {
    const onLogin = vi.fn(() => Promise.reject(new Error("netzwerk")));
    render(<LoginPage onLogin={onLogin} />);

    await userEvent.click(screen.getByRole("button", { name: de.login.button }));

    expect((await screen.findByRole("alert")).textContent).toBe(de.callback.failed);
    expect((screen.getByRole("button", { name: de.login.button }) as HTMLButtonElement).disabled).toBe(
      false,
    );
  });

  it("weist darauf hin, dass ein Mensch entscheidet", () => {
    render(<LoginPage onLogin={() => Promise.resolve()} />);

    expect(screen.getByText(de.login.intro)).toBeTruthy();
  });
});
