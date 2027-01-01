import { describe, expect, it } from "vitest";
import { tokenFromQrText, tokenFromStartParam } from "./parse";

describe("sample codes", () => {
  it("reads the token from a printed label", () => {
    expect(tokenFromQrText("https://t.me/chem_bot?startapp=s_ABCDEF234567")).toBe("ABCDEF234567");
  });

  it("ignores other codes and invite links", () => {
    expect(tokenFromQrText("https://example.com/?startapp=s_ABCDEF234567")).toBeNull();
    expect(tokenFromQrText("https://t.me/chem_bot?start=ref_abc")).toBeNull();
    expect(tokenFromStartParam("ref_ABCDEF234567")).toBeNull();
    expect(tokenFromStartParam("inbox")).toBeNull();
    expect(tokenFromStartParam(undefined)).toBeNull();
  });
});
