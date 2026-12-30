import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import type { AuthClient, AuthUser } from "./oidc";

export type AuthState =
  | { readonly status: "loading" }
  | { readonly status: "anonymous" }
  | { readonly status: "authenticated"; readonly user: AuthUser };

export interface AuthContextValue {
  readonly state: AuthState;
  login(): Promise<void>;
  /** Schließt die Anmeldung nach der Rückkehr von Keycloak ab (Code gegen Token tauschen). */
  completeLogin(): Promise<void>;
  logout(): Promise<void>;
  /** Liefert den Access-Token, oder null, wenn niemand angemeldet oder der Token abgelaufen ist. */
  getAccessToken(): Promise<string | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({
  client,
  children,
}: {
  readonly client: AuthClient;
  readonly children: ReactNode;
}) {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  const refresh = useCallback(async () => {
    const user = await client.getUser();
    if (user && !user.expired) {
      setState({ status: "authenticated", user });
    } else {
      setState({ status: "anonymous" });
    }
  }, [client]);

  useEffect(() => {
    let active = true;
    void client.getUser().then((user) => {
      if (!active) return;
      setState(user && !user.expired ? { status: "authenticated", user } : { status: "anonymous" });
    });
    const unsubscribe = client.subscribe(() => {
      void refresh();
    });
    return () => {
      active = false;
      unsubscribe();
    };
  }, [client, refresh]);

  // Stabile Identität: Seiten laden Daten in useEffect mit diesem Aufruf als Abhängigkeit.
  // Wechselt die Funktion bei jeder Zustandsänderung, lädt jede Seite doppelt.
  const getAccessToken = useCallback(async () => {
    const user = await client.getUser();
    return user && !user.expired ? user.accessToken : null;
  }, [client]);

  const value = useMemo<AuthContextValue>(
    () => ({
      state,
      login: () => client.signinRedirect(),
      completeLogin: async () => {
        await client.signinRedirectCallback();
        await refresh();
      },
      logout: () => client.signoutRedirect(),
      getAccessToken,
    }),
    [client, getAccessToken, refresh, state],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (context === null) {
    throw new Error("useAuth muss innerhalb von AuthProvider verwendet werden.");
  }
  return context;
}
