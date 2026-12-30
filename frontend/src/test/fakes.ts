import { vi } from "vitest";

import type { AuthClient, AuthUser } from "../auth/oidc";

/** Ersatz für den Anmelde-Client. Alle Aufrufe sind Spione, die Tests auswerten können. */
export function fakeAuthClient(user: AuthUser | null = null) {
  return {
    getUser: vi.fn<() => Promise<AuthUser | null>>(() => Promise.resolve(user)),
    signinRedirect: vi.fn<() => Promise<void>>(() => Promise.resolve()),
    signinRedirectCallback: vi.fn<() => Promise<void>>(() => Promise.resolve()),
    signoutRedirect: vi.fn<() => Promise<void>>(() => Promise.resolve()),
    subscribe: vi.fn<(onChange: () => void) => () => void>(() => () => undefined),
  } satisfies { [K in keyof AuthClient]: unknown };
}

export function validUser(overrides: Partial<AuthUser> = {}): AuthUser {
  return {
    accessToken: "token-1",
    expired: false,
    subject: "user-1",
    ...overrides,
  };
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}
