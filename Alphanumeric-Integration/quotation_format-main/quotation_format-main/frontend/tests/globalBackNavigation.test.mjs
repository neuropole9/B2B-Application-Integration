import assert from "node:assert/strict";
import test from "node:test";
import { resolveGlobalBackAction } from "../src/dashboard/globalBackNavigation.ts";

test("returns to B2B only from the Quotations category page", () => {
  for (const pathname of ["/", "/quotations", "/quotations/", "/quotations/new"]) {
    assert.deepEqual(resolveGlobalBackAction(pathname), {
      type: "return-to-b2b",
    });
  }
});

test("steps through Automation quotation parents", () => {
  assert.deepEqual(resolveGlobalBackAction("/quotations/automation"), {
    type: "automation",
    view: "select-category",
  });
  assert.deepEqual(resolveGlobalBackAction("/quotations/new/automation"), {
    type: "automation",
    view: "overview",
  });
  assert.deepEqual(resolveGlobalBackAction("/quotations/quote-42/edit"), {
    type: "automation",
    view: "overview",
  });
  assert.deepEqual(resolveGlobalBackAction("/quotations/quote-42"), {
    type: "automation",
    view: "overview",
  });
});

test("routes Lighting, General, Invoice, Purchase Order, Pingo, and users to their parents", () => {
  assert.deepEqual(resolveGlobalBackAction("/quotations/lighting/new"), {
    type: "module",
    module: "lighting",
    fallback: "/quotations/lighting",
  });
  assert.deepEqual(resolveGlobalBackAction("/quotations/lighting/"), {
    type: "module",
    module: "lighting",
    fallback: "/quotations",
  });
  assert.deepEqual(resolveGlobalBackAction("/quotations/general"), {
    type: "module",
    module: "general",
    fallback: "/quotations",
  });
  assert.deepEqual(resolveGlobalBackAction("/quotations/invoice"), {
    type: "navigate",
    path: "/quotations",
  });
  assert.deepEqual(resolveGlobalBackAction("/quotations/invoice/create"), {
    type: "module",
    module: "invoice",
    fallback: "/quotations/invoice",
  });
  assert.deepEqual(resolveGlobalBackAction("/quotations/invoice/edit/1"), {
    type: "module",
    module: "invoice",
    fallback: "/quotations/invoice/invoices",
  });
  for (const pathname of ["/purchase-orders", "/pingo-screens", "/employees"]) {
    assert.deepEqual(resolveGlobalBackAction(pathname), {
      type: "navigate",
      path: "/quotations",
    });
  }
});

test("returns nested project pages to their explicit parent routes", () => {
  assert.deepEqual(resolveGlobalBackAction("/projects/42/tasks"), {
    type: "navigate",
    path: "/projects/42",
  });
  assert.deepEqual(resolveGlobalBackAction("/projects/42"), {
    type: "navigate",
    path: "/projects",
  });
  assert.deepEqual(resolveGlobalBackAction("/projects"), {
    type: "navigate",
    path: "/",
  });
});
