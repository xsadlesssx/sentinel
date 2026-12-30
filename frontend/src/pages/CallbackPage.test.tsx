import { render, screen } from "@testing-library/react";
import { StrictMode } from "react";
import { describe, expect, it, vi } from "vitest";

import { de } from "../i18n/de";
import { CallbackPage } from "./CallbackPage";

describe("CallbackPage", () => {
  it("tauscht den Code genau einmal, auch im StrictMode mit doppelten Effekten", () => {
    // Das Promise bleibt offen, damit kein Redirect ausgelöst wird.
    const completeLogin = vi.fn(() => new Promise<void>(() => undefined));

    render(
      <StrictMode>
        <CallbackPage completeLogin={completeLogin} />
      </StrictMode>,
    );

    expect(completeLogin).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status").textContent).toBe(de.callback.working);
  });

  it("zeigt bei fehlgeschlagenem Tausch eine Fehlermeldung mit Rückweg", async () => {
    const completeLogin = vi.fn(() => Promise.reject(new Error("ungültiger code")));

    render(<CallbackPage completeLogin={completeLogin} />);

    expect((await screen.findByRole("alert")).textContent).toBe(de.callback.failed);
    expect(screen.getByRole("link", { name: de.callback.retry }).getAttribute("href")).toBe("/");
  });
});
