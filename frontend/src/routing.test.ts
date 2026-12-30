import { describe, expect, it } from "vitest";

import { routeFor } from "./routing";

describe("routeFor", () => {
  it.each([
    ["/", "dashboard"],
    ["", "dashboard"],
    ["/callback", "callback"],
    ["/callback/", "callback"],
    ["/unbekannt", "not-found"],
  ] as const)("ordnet %s der Route %s zu", (path, expected) => {
    expect(routeFor(path)).toBe(expected);
  });
});
