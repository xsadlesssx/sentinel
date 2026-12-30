import { UserManager, WebStorageStateStore, type UserManagerSettings, type User } from "oidc-client-ts";

import type { AppConfig } from "../config";

/** Das Minimum, das die Oberfläche von einem Nutzer braucht. */
export interface AuthUser {
  readonly accessToken: string;
  readonly expired: boolean;
  readonly subject: string;
}

/** Schnittstelle zur Anmeldung. Die Oberfläche kennt nur diese Schnittstelle, nicht oidc-client-ts. */
export interface AuthClient {
  getUser(): Promise<AuthUser | null>;
  signinRedirect(): Promise<void>;
  signinRedirectCallback(): Promise<void>;
  signoutRedirect(): Promise<void>;
  /** Meldet Änderungen am Anmeldestatus. Gibt eine Funktion zum Abmelden des Listeners zurück. */
  subscribe(onChange: () => void): () => void;
}

/**
 * OIDC mit Authorization Code und PKCE (S256, erzwungen durch den Client in Keycloak).
 * Der Token liegt in sessionStorage: nur für den Tab, nicht über Neustarts hinweg.
 */
export function oidcSettings(config: AppConfig, origin: string): UserManagerSettings {
  return {
    authority: config.oidcAuthority,
    client_id: config.oidcClientId,
    redirect_uri: `${origin}/callback`,
    post_logout_redirect_uri: `${origin}/`,
    response_type: "code",
    scope: "openid profile",
    loadUserInfo: false,
    automaticSilentRenew: false,
    userStore: new WebStorageStateStore({ store: window.sessionStorage }),
  };
}

export function createAuthClient(manager: UserManager): AuthClient {
  return {
    async getUser() {
      const user = await manager.getUser();
      return user ? toAuthUser(user) : null;
    },
    signinRedirect: () => manager.signinRedirect(),
    async signinRedirectCallback() {
      await manager.signinRedirectCallback();
    },
    signoutRedirect: () => manager.signoutRedirect(),
    subscribe(onChange) {
      manager.events.addUserLoaded(onChange);
      manager.events.addUserUnloaded(onChange);
      manager.events.addAccessTokenExpired(onChange);
      return () => {
        manager.events.removeUserLoaded(onChange);
        manager.events.removeUserUnloaded(onChange);
        manager.events.removeAccessTokenExpired(onChange);
      };
    },
  };
}

export function createUserManager(config: AppConfig, origin: string = window.location.origin) {
  return new UserManager(oidcSettings(config, origin));
}

export function toAuthUser(user: User): AuthUser {
  return {
    accessToken: user.access_token,
    expired: user.expired ?? true,
    subject: user.profile.sub,
  };
}
