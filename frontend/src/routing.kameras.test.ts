import { describe, expect, it } from "vitest";

import { routeFor } from "./routing";

describe("routeFor /kameras", () => {
  it("erkennt die Kamera-Seite mit und ohne Schrägstrich", () => {
    expect(routeFor("/kameras")).toBe("cameras");
    expect(routeFor("/kameras/")).toBe("cameras");
  });
});
