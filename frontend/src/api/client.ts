/** Aufrufe der Sentinel-API. Fehler im Format RFC 7807 werden in ApiError übersetzt. */

export interface Me {
  readonly subject: string;
  readonly roles: readonly string[];
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

export async function fetchMe(
  baseUrl: string,
  accessToken: string,
  fetchImpl: FetchLike = (input, init) => fetch(input, init),
): Promise<Me> {
  const response = await fetchImpl(`${baseUrl}/api/v1/me`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    credentials: "omit",
  });

  if (!response.ok) {
    throw new ApiError(response.status, await problemMessage(response));
  }
  return parseMe(await response.json());
}

/** Prüft die Antwort zur Laufzeit. Unerwartete Form führt zu einem Fehler, nicht zu falschen Daten. */
export function parseMe(body: unknown): Me {
  if (typeof body !== "object" || body === null) {
    throw new ApiError(502, "Unerwartete Antwort der Zentrale.");
  }
  const { subject, roles } = body as Record<string, unknown>;
  if (typeof subject !== "string" || !Array.isArray(roles) || !roles.every((r) => typeof r === "string")) {
    throw new ApiError(502, "Unerwartete Antwort der Zentrale.");
  }
  return { subject, roles: [...roles] };
}

export async function problemMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (typeof body === "object" && body !== null && "detail" in body) {
      const detail = (body as { detail: unknown }).detail;
      if (typeof detail === "string") return detail;
    }
  } catch {
    // Antwort ist kein JSON. Die generische Meldung unten greift.
  }
  return response.status === 401
    ? "Die Anmeldung ist ungültig oder abgelaufen."
    : "Die Zentrale konnte nicht erreicht werden.";
}
