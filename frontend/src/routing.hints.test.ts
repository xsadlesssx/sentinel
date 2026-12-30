import { describe, expect, it } from "vitest";

import { hintIdFor, routeFor } from "./routing";

const ID = "5f0c1e2a-9b7d-4c1e-8a22-3f6d1b0e7c11";

describe("routeFor für Prüfbereiche", () => {
  it("erkennt die Hinweisliste, die Prüfansicht und das Datenschutz-Center", () => {
    expect(routeFor("/hinweise")).toBe("hints");
    expect(routeFor("/hinweise/")).toBe("hints");
    expect(routeFor(`/hinweise/${ID}`)).toBe("hint-detail");
    expect(routeFor("/datenschutz")).toBe("datenschutz");
  });

  it("lehnt Hinweis-IDs ab, die keine UUID sind", () => {
    expect(routeFor("/hinweise/../admin")).toBe("not-found");
    expect(routeFor("/hinweise/abc")).toBe("not-found");
    expect(hintIdFor(`/hinweise/${ID}`)).toBe(ID);
    expect(hintIdFor("/hinweise/x")).toBeNull();
  });
});
