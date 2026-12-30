/** Fehlertext für die Anzeige. ApiError-Meldungen stammen von der Zentrale (Deutsch). */
export function messageOf(caught: unknown, fallback: string): string {
  return caught instanceof Error && caught.message ? caught.message : fallback;
}
