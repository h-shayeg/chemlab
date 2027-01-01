import type { UseFormSetError } from "react-hook-form";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/errors";
import { applyServerErrors } from "./forms";

type TestFields = {
  title: string;
  description: string;
};

describe("forms.ts", () => {
  it("nested_loc_becomes_dotted_path", () => {
    type Nested = { metadata: { scans: string } };
    const setError = vi.fn<UseFormSetError<Nested>>();
    const err = new ApiError(422, "VALIDATION_ERROR", "Invalid", {
      details: [
        { loc: ["body", "metadata", "scans"], msg: "کم است" },
        { loc: ["body"], msg: "x" },
      ],
    });

    expect(applyServerErrors<Nested>(err, setError)).toBe(true);
    expect(setError).toHaveBeenCalledTimes(1);
    expect(setError).toHaveBeenCalledWith("metadata.scans", { message: "کم است" });
  });

  it("applies_422_details_to_fields", () => {
    const setError = vi.fn<UseFormSetError<TestFields>>();
    const err = new ApiError(422, "VALIDATION_ERROR", "Invalid", {
      details: [
        { loc: ["body", "title"], msg: "عنوان الزامی است" },
        { loc: ["body", "description"], msg: "خیلی طولانی است" },
      ],
    });

    expect(applyServerErrors<TestFields>(err, setError)).toBe(true);
    expect(setError).toHaveBeenCalledWith("title", { message: "عنوان الزامی است" });
    expect(setError).toHaveBeenCalledWith("description", { message: "خیلی طولانی است" });

    setError.mockClear();
    expect(applyServerErrors<TestFields>(new ApiError(500, "INTERNAL", "fail"), setError)).toBe(
      false,
    );
    expect(setError).not.toHaveBeenCalled();
  });
});
