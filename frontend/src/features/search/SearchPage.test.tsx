import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { stubFetch } from "../../test/fetchStub";
import { renderRoute, TEST_WORKSPACE_ID } from "../../test/renderRoute";
import { readValues, searchParams, writeValues } from "./filters";

describe("search_filters", () => {
  it("types_numbers_and_wraps_the_reagent_for_containment", () => {
    const values = readValues(
      new URLSearchParams("q=%20cu%20&c.temperature_c=۱۸۰&c.ph=abc&c.reagent=urea&m.step=0.02"),
    );
    const params = searchParams(values, [
      { key: "step", label: "step", kind: "number", required: false },
    ]);
    expect(params.q).toBe("cu");
    expect(JSON.parse(params.conditions ?? "")).toEqual({
      temperature_c: 180,
      reagents: [{ name: "urea" }],
    });
    expect(JSON.parse(params.run_metadata ?? "")).toEqual({ step: 0.02 });
  });

  it("keeps_the_filters_through_the_address", () => {
    const url = "q=cu&type=XRD&from=2026-12-01&c.solvent=water&m.radiation=Cu";
    expect(writeValues(readValues(new URLSearchParams(url))).toString()).toBe(url);
  });
});

describe("search_page", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("searches_what_was_typed_and_puts_it_in_the_address", async () => {
    const stub = stubFetch({
      "GET /api/v1/test-types": { status: 200, body: [] },
      [`GET /api/v1/w/${TEST_WORKSPACE_ID}/search`]: {
        status: 200,
        body: { items: [], next_cursor: null },
      },
    });
    const { router } = await renderRoute("/search");

    fireEvent.change(await screen.findByLabelText("کد یا نام ماده"), {
      target: { value: "copper" },
    });

    await waitFor(() =>
      expect(stub.calls.some((call) => call.url.searchParams.get("q") === "copper")).toBe(true),
    );
    expect(router.state.location.search).toBe("?q=copper");
    expect(await screen.findByText("نمونه‌ای پیدا نشد.")).toBeInTheDocument();
  });

  it("survives_a_change_of_test_type_and_drops_the_old_settings", async () => {
    const schema = { properties: { step: { type: "number", title: "گام" } } };
    stubFetch({
      "GET /api/v1/test-types": {
        status: 200,
        body: [
          { code: "XRD", name_fa: "پراش", metadata_schema: schema },
          { code: "SEM", name_fa: "میکروسکوپ", metadata_schema: {} },
        ],
      },
      [`GET /api/v1/w/${TEST_WORKSPACE_ID}/search`]: {
        status: 200,
        body: { items: [], next_cursor: null },
      },
    });
    const { router } = await renderRoute("/search?type=XRD&m.step=2");
    expect(await screen.findByLabelText("گام")).toHaveValue("2");

    fireEvent.change(screen.getByLabelText("نوع آزمایش"), { target: { value: "SEM" } });

    await waitFor(() => expect(router.state.location.search).toBe("?type=SEM"));
    expect(screen.queryByLabelText("گام")).not.toBeInTheDocument();
  });
});
