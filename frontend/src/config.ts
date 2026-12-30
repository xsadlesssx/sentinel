/** Laufzeitkonfiguration aus Vite-Umgebungsvariablen. Fehlende Werte brechen früh ab. */
export interface AppConfig {
  readonly oidcAuthority: string;
  readonly oidcClientId: string;
  readonly apiBaseUrl: string;
}

type Env = Readonly<Record<string, string | boolean | undefined>>;

export function readConfig(env: Env): AppConfig {
  return {
    oidcAuthority: stripTrailingSlash(requireValue(env, "VITE_OIDC_AUTHORITY")),
    oidcClientId: requireValue(env, "VITE_OIDC_CLIENT_ID"),
    apiBaseUrl: stripTrailingSlash(requireValue(env, "VITE_API_BASE_URL")),
  };
}

function requireValue(env: Env, key: string): string {
  const value = env[key];
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(`Konfiguration fehlt: ${key}. Bitte frontend/.env.local anlegen.`);
  }
  return value.trim();
}

function stripTrailingSlash(value: string): string {
  return value.endsWith("/") ? value.slice(0, -1) : value;
}
