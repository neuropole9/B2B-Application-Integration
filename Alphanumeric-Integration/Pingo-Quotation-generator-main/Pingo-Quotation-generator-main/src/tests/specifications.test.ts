import { describe, expect, it } from "vitest";
import { initialState, makeQuotation } from "../domain/defaults";
import { countSpecCells, convertLegacySpecs, insertSpecPair, insertSpecRow, makeSpecPair, makeSpecRow } from "../domain/specifications";
import { migrateState } from "../data/storage";
import { validateForIssue, calculateTotals } from "../domain/calculations";

const technical = (quote: ReturnType<typeof makeQuotation>) => quote.sections.find((item) => item.id === "technical-specification")!;

describe("flexible section-based technical specifications", () => {
  it("seeds reference PDF values in ordered Module, Cabinet and Screen groups", () => {
    const quote = makeQuotation();
    const section = technical(quote);
    expect(quote.sections.map((item) => item.title)).toEqual([
      "Scope of Application", "Application Precautions", "Product Specification", "Module Pictures", "Technical Specification", "Terms & Conditions"
    ]);
    expect(section.kind).toBe("specifications");
    expect(section.specGroups!.map((item) => item.title)).toEqual(["Module", "Cabinet", "Screen"]);
    expect(section.specGroups![0].rows[0].pairs[0].value).toBe("4 mm");
    expect(section.specGroups![0].rows[0].pairs[1].value).toBe("62,500 dots/m²");
    expect(section.specGroups![1].rows[0].pairs).toHaveLength(1);
    expect(countSpecCells(section.specGroups![1].rows[0])).toBe(2);
    expect(countSpecCells(section.specGroups![2].rows[0])).toBe(4);
  });

  it("inserts new rows above and below, and new column pairs inside a chosen row", () => {
    const first = makeSpecRow([makeSpecPair("Brightness", "5000 cd/m2")]);
    const inserted = makeSpecPair("Viewing angle", "140 degrees");
    const nextPairs = insertSpecPair(first.pairs, 1, inserted);
    expect(nextPairs.map((pair) => pair.label)).toEqual(["Brightness", "Viewing angle"]);
    expect(countSpecCells({ ...first, pairs: nextPairs })).toBe(4);
    const another = makeSpecRow();
    expect(insertSpecRow([first], 0, another).map((row) => row.id)).toEqual([another.id, first.id]);
    expect(insertSpecRow([first], 1, another).map((row) => row.id)).toEqual([first.id, another.id]);
  });

  it("migrates old standalone entries without deleting original quotation values", () => {
    const original = initialState();
    const quote = makeQuotation();
    quote.sections = quote.sections.filter((s) => !["product-specification", "module-pictures", "technical-specification"].includes(s.id));
    quote.technicalSpecs = [
      { id: "one", category: "Module", label: "Pixel pitch", value: "4", unit: "mm", secondLabel: "Density", secondValue: "62500" },
      { id: "two", category: "Cabinet", label: "Weight", value: "30.3 kg", fullWidth: true }
    ];
    original.schemaVersion = undefined;
    original.quotations = [quote];
    const migrated = migrateState(original);
    const upgraded = migrated.quotations[0];
    expect(upgraded.quoteNumber).toBe(quote.quoteNumber);
    expect(upgraded.rows).toEqual(quote.rows);
    expect(migrated.schemaVersion).toBe(3);
    expect(technical(upgraded).specGroups!.map((g) => g.title)).toEqual(["Module", "Cabinet"]);
    expect(technical(upgraded).specGroups![0].rows[0].pairs).toHaveLength(2);
    expect(technical(upgraded).specGroups![1].rows[0].pairs).toHaveLength(1);
    expect(convertLegacySpecs(quote.technicalSpecs)[0].rows[0].pairs[0].value).toBe("4 mm");
    upgraded.sections = upgraded.sections.filter((section) => section.id !== "technical-specification");
    expect(migrateState(migrated).quotations[0].sections.map((s) => s.id)).not.toContain("technical-specification");
  });

  it("reproduces the reference quotation totals, with 18 percent GST", () => {
    const totals = calculateTotals(makeQuotation());
    expect(totals.subtotal).toBe("4380000.00");
    expect(totals.taxes[0].amount).toBe("788400.00");
    expect(totals.grandTotal).toBe("5168400.00");
  });

  it("prevents issuing a specification row with missing label or value", () => {
    const quote = makeQuotation();
    technical(quote).specGroups![0].rows[0].pairs[0].label = "";
    expect(validateForIssue(quote).some((error) => error.includes("requires a label and a value"))).toBe(true);
  });
});
