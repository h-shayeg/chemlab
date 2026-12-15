import { describe, expect, it } from "vitest";
import { canDelete, canEdit } from "./roles";

describe("roles.ts", () => {
  it("viewer_cannot_edit_member_cannot_delete", () => {
    expect(canEdit("viewer")).toBe(false);
    expect(canEdit("member")).toBe(true);
    expect(canEdit("admin")).toBe(true);
    expect(canEdit("owner")).toBe(true);

    expect(canDelete("viewer")).toBe(false);
    expect(canDelete("member")).toBe(false);
    expect(canDelete("admin")).toBe(true);
    expect(canDelete("owner")).toBe(true);
  });
});
