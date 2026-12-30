export type Route =
  | "dashboard"
  | "callback"
  | "hints"
  | "hint-detail"
  | "datenschutz"
  | "cameras"
  | "not-found";

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Eine kleine Routing-Funktion. Es gibt nur wenige Seiten, daher kein Router. */
export function routeFor(pathname: string): Route {
  const normalized = pathname.replace(/\/+$/, "") || "/";
  if (normalized === "/") return "dashboard";
  if (normalized === "/callback") return "callback";
  if (normalized === "/hinweise") return "hints";
  if (normalized === "/datenschutz") return "datenschutz";
  if (normalized === "/kameras") return "cameras";
  if (hintIdFor(normalized) !== null) return "hint-detail";
  return "not-found";
}

/** Liefert die Hinweis-ID aus /hinweise/<id>, sonst null. Ungültige IDs werden abgelehnt. */
export function hintIdFor(pathname: string): string | null {
  const match = /^\/hinweise\/([^/]+)$/.exec(pathname.replace(/\/+$/, ""));
  if (!match?.[1] || !UUID_PATTERN.test(match[1])) return null;
  return match[1];
}
