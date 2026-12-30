import { describe, expect, it, vi } from "vitest";

import { ApiError, fetchMe, parseMe } from "./client";
import { jsonResponse } from "../test/fakes";

describe("fetchMe", () => {
  it("sendet den Token als Bearer-Header und liefert die Profildaten", async () => {
    const fetchImpl = vi.fn(async () => jsonResponse({ subject: "u-1", roles: ["admin"] }));

    const me = await fetchMe("http://api.test", "tok-1", fetchImpl);

    expect(me).toEqual({ subject: "u-1", roles: ["admin"] });
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://api.test/api/v1/me",
      expect.objectContaining({
        method: "GET",
        credentials: "omit",
        headers: expect.objectContaining({ Authorization: "Bearer tok-1" }) as unknown,
      }),
    );
  });

  it("übernimmt die Meldung aus dem Problem-Details-Body", async () => {
    const fetchImpl = vi.fn(async () =>
      jsonResponse({ status: 401, detail: "Die Anmeldung ist ungültig oder abgelaufen." }, 401),
    );

    const error = await fetchMe("http://api.test", "tok", fetchImpl).catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(401);
    expect((error as ApiError).message).toBe("Die Anmeldung ist ungültig oder abgelaufen.");
  });

  it("nutzt eine generische Meldung, wenn die Antwort kein JSON ist", async () => {
    const fetchImpl = vi.fn(async () => new Response("<html>Fehler</html>", { status: 500 }));

    const error = await fetchMe("http://api.test", "tok", fetchImpl).catch((e: unknown) => e);

    expect((error as ApiError).status).toBe(500);
    expect((error as ApiError).message).toBe("Die Zentrale konnte nicht erreicht werden.");
  });
});

describe("parseMe", () => {
  it("lehnt eine unerwartete Form ab", () => {
    expect(() => parseMe({ subject: 1, roles: [] })).toThrow(ApiError);
    expect(() => parseMe({ subject: "u", roles: [1] })).toThrow(ApiError);
    expect(() => parseMe(null)).toThrow(ApiError);
  });
});
