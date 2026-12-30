import { WebStorageStateStore, type User, type UserManager } from "oidc-client-ts";
import { describe, expect, it, vi } from "vitest";

import type { AppConfig } from "../config";
import { createAuthClient, oidcSettings, toAuthUser } from "./oidc";

const config: AppConfig = {
  oidcAuthority: "http://auth.test/realms/sentinel",
  oidcClientId: "sentinel-web",
  apiBaseUrl: "http://api.test",
};

describe("oidcSettings", () => {
  it("nutzt den Authorization-Code-Flow mit offenem Scope openid", () => {
    const settings = oidcSettings(config, "http://localhost:5173");

    expect(settings.response_type).toBe("code");
    expect(settings.scope).toContain("openid");
    expect(settings.client_id).toBe("sentinel-web");
    expect(settings.authority).toBe("http://auth.test/realms/sentinel");
  });

  it("leitet auf die eigene Origin zurück und lädt keine automatische Erneuerung", () => {
    const settings = oidcSettings(config, "http://localhost:5173");

    expect(settings.redirect_uri).toBe("http://localhost:5173/callback");
    expect(settings.post_logout_redirect_uri).toBe("http://localhost:5173/");
    expect(settings.automaticSilentRenew).toBe(false);
  });

  it("hält Tokens in einem Web-Storage-Speicher", () => {
    expect(oidcSettings(config, "http://x").userStore).toBeInstanceOf(WebStorageStateStore);
  });
});

describe("toAuthUser", () => {
  it("übernimmt Token und Subject und behandelt fehlendes expired als abgelaufen", () => {
    const user = { access_token: "tok", profile: { sub: "u-9" } } as unknown as User;

    expect(toAuthUser(user)).toEqual({ accessToken: "tok", expired: true, subject: "u-9" });
  });
});

describe("createAuthClient", () => {
  function fakeManager(user: User | null) {
    const events = {
      addUserLoaded: vi.fn(),
      addUserUnloaded: vi.fn(),
      addAccessTokenExpired: vi.fn(),
      removeUserLoaded: vi.fn(),
      removeUserUnloaded: vi.fn(),
      removeAccessTokenExpired: vi.fn(),
    };
    return {
      manager: {
        getUser: vi.fn(() => Promise.resolve(user)),
        signinRedirect: vi.fn(() => Promise.resolve()),
        signinRedirectCallback: vi.fn(() => Promise.resolve(user)),
        signoutRedirect: vi.fn(() => Promise.resolve()),
        events,
      } as unknown as UserManager,
      events,
    };
  }

  it("meldet Nutzer und Token ohne oidc-client-ts-Typen nach außen", async () => {
    const user = { access_token: "tok", expired: false, profile: { sub: "u-1" } } as unknown as User;
    const { manager } = fakeManager(user);

    await expect(createAuthClient(manager).getUser()).resolves.toEqual({
      accessToken: "tok",
      expired: false,
      subject: "u-1",
    });
  });

  it("meldet sich bei allen Änderungs-Ereignissen ab, wenn der Listener entfernt wird", () => {
    const { manager, events } = fakeManager(null);
    const onChange = vi.fn();

    const unsubscribe = createAuthClient(manager).subscribe(onChange);
    unsubscribe();

    expect(events.addUserLoaded).toHaveBeenCalledWith(onChange);
    expect(events.addUserUnloaded).toHaveBeenCalledWith(onChange);
    expect(events.addAccessTokenExpired).toHaveBeenCalledWith(onChange);
    expect(events.removeUserLoaded).toHaveBeenCalledWith(onChange);
    expect(events.removeUserUnloaded).toHaveBeenCalledWith(onChange);
    expect(events.removeAccessTokenExpired).toHaveBeenCalledWith(onChange);
  });
});
