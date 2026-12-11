import { describe, expect, it } from "vitest";
import { defaultColumns, makeQuotation, makeRow } from "../domain/defaults";
import { calculateTotals, validateForIssue, validateRows } from "../domain/calculations";

describe("quotation business rules", () => {
  it("calculates two rows with GST using decimal arithmetic", () => {
    const quote = makeQuotation();
    quote.rows = quote.rows.slice(0, 2);
    const totals = calculateTotals(quote);
    expect(totals.subtotal).toBe("4305000.00");
    expect(totals.taxes[0].amount).toBe("774900.00");
    expect(totals.grandTotal).toBe("5079900.00");
  });

  it("allows ten rows and rejects eleven rows", () => {
    const quote = makeQuotation();
    const columns = defaultColumns();
    quote.columns = columns;
    quote.rows = Array.from({ length: 10 }, (_, i) =>
      makeRow(columns, { description: `Item ${i + 1}`, quantity: "1", rate: "10" })
    );
    expect(validateRows(quote)).toEqual([]);
    quote.rows.push(makeRow(columns, { description: "Overflow", quantity: "1", rate: "10" }));
    expect(validateRows(quote)).toContain("Quotation Abstract cannot exceed 10 data rows.");
  });

  it("keeps blank, zero, included and client-scope pricing distinct", () => {
    const quote = makeQuotation();
    const columns = defaultColumns();
    quote.columns = columns;
    quote.rows = [
      makeRow(columns, { description: "Blank price", quantity: "1", rate: "" }),
      makeRow(columns, { description: "Zero price", quantity: "1", rate: "0" }),
      makeRow(columns, { description: "Included item", quantity: "", rate: "Included" }),
      makeRow(columns, { description: "Client scope item", quantity: "", rate: "Client Scope" })
    ];
    expect(calculateTotals(quote).incompletePricing).toEqual(["Blank price"]);
    quote.financialConfig.allowUnpricedProposal = true;
    expect(validateForIssue(quote).some((error) => error.includes("Incomplete pricing"))).toBe(false);
  });

  it("rejects invalid quantities and negative values", () => {
    const quote = makeQuotation();
    quote.rows[0].cells.quantity.value = "abc";
    quote.rows[1].cells.rate.value = "-5";
    const errors = validateForIssue(quote);
    expect(errors.some((error) => error.includes("invalid Quantity"))).toBe(true);
    expect(errors.some((error) => error.includes("negative Rate"))).toBe(true);
  });

  it("supports column rename and reorder without losing cell values", () => {
    const quote = makeQuotation();
    const descriptionId = quote.columns.find((column) => column.role === "description")!.id;
    const original = quote.rows[0].cells[descriptionId].value;
    quote.columns = [...quote.columns].reverse();
    quote.columns.find((column) => column.id === descriptionId)!.header = "Item Description";
    expect(quote.rows[0].cells[descriptionId].value).toBe(original);
  });
});
