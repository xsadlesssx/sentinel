import { describe, expect, it } from "vitest";

import { readConfig } from "./config";

describe("readConfig", () => {
  it("liest die Werte und entfernt abschließende Schrägstriche", () => {
    const config = readConfig({
      VITE_OIDC_AUTHORITY: "http://localhost:8080/realms/sentinel/",
      VITE_OIDC_CLIENT_ID: "sentinel-web",
      VITE_API_BASE_URL: "http://localhost:8000/",
    });

    expect(config).toEqual({
      oidcAuthority: "http://localhost:8080/realms/sentinel",
      oidcClientId: "sentinel-web",
      apiBaseUrl: "http://localhost:8000",
    });
  });

  it("bricht ab, wenn ein Wert fehlt, und nennt die Variable", () => {
    expect(() =>
      readConfig({ VITE_OIDC_CLIENT_ID: "sentinel-web", VITE_API_BASE_URL: "http://x" }),
    ).toThrow(/VITE_OIDC_AUTHORITY/);
  });

  it("behandelt leere Werte wie fehlende", () => {
    expect(() =>
      readConfig({
        VITE_OIDC_AUTHORITY: "   ",
        VITE_OIDC_CLIENT_ID: "sentinel-web",
        VITE_API_BASE_URL: "http://x",
      }),
    ).toThrow(/VITE_OIDC_AUTHORITY/);
  });
});
