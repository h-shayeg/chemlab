import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/errors";
import { applyServerErrors } from "./forms";

describe("forms.ts", () => {
  it("applies_422_details_to_fields", () => {
    const setError = vi.fn<(name: string, error: { message: string }) => void>();
    const err = new ApiError(422, "VALIDATION_ERROR", "Invalid", {
      details: [
        { loc: ["body", "title"], msg: "عنوان الزامی است" },
        { loc: ["body", "description"], msg: "خیلی طولانی است" },
      ],
    });

    expect(applyServerErrors<Record<string, string>>(err, setError)).toBe(true);
    expect(setError).toHaveBeenCalledWith("title", { message: "عنوان الزامی است" });
    expect(setError).toHaveBeenCalledWith("description", { message: "خیلی طولانی است" });

    setError.mockClear();
    expect(
      applyServerErrors<Record<string, string>>(new ApiError(500, "INTERNAL", "fail"), setError),
    ).toBe(false);
    expect(setError).not.toHaveBeenCalled();
  });
});
