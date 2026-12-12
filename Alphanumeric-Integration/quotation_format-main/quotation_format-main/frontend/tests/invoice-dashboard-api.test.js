import assert from "node:assert/strict";
import test from "node:test";
import api, {
  getApiError,
  parseDashboardStats,
} from "../src/features/invoice/api.js";

const emptyDashboard = {
  total_invoices: 0,
  total_value: 0,
  paid_invoices: 0,
  unpaid_invoices: 0,
  recent_invoices: [],
};

test("accepts dashboard response with no invoices", () => {
  assert.deepEqual(parseDashboardStats(emptyDashboard), emptyDashboard);
});

test("uses the same-origin Invoice API routed by Nginx", () => {
  assert.equal(api.defaults.baseURL, "/api/invoice");
});

test("rejects a dashboard response missing its invoice list", () => {
  const incompleteDashboard = { ...emptyDashboard };
  delete incompleteDashboard.recent_invoices;
  assert.throws(
    () => parseDashboardStats(incompleteDashboard),
    /unexpected response/,
  );
});

test("rejects malformed entries in the recent invoice list", () => {
  assert.throws(
    () =>
      parseDashboardStats({
        ...emptyDashboard,
        recent_invoices: [null],
      }),
    /unexpected response/,
  );
});

test("uses a useful action-specific message for PDF server errors", () => {
  assert.equal(
    getApiError(
      {
        message: "Request failed with status code 500",
        response: { status: 500 },
      },
      "Could not view invoice PDF",
    ),
    "Could not view invoice PDF",
  );
});
