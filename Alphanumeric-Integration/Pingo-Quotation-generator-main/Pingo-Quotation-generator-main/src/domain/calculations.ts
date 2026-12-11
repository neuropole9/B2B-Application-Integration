import Decimal from "decimal.js";
import type { FinancialConfig, Quotation, QuoteRow, QuoteTotals } from "./types";

const money = (value: Decimal) => value.toDecimalPlaces(2, Decimal.ROUND_HALF_UP);
const isSpecial = (value: string) => ["included", "client scope", "client-scope"].includes(value.trim().toLowerCase());
const parseDecimal = (value: string): Decimal | null => {
  const cleaned = value.replace(/,/g, "").trim();
  if (!cleaned) return null;
  if (!/^-?\d+(\.\d+)?$/.test(cleaned)) return null;
  return new Decimal(cleaned);
};

export const currencyFormatter = (currency: string) =>
  new Intl.NumberFormat(currency === "INR" ? "en-IN" : "en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 2
  });

export function validateRows(quotation: Pick<Quotation, "rows" | "columns">): string[] {
  const errors: string[] = [];
  if (quotation.rows.length > 10) errors.push("Quotation Abstract cannot exceed 10 data rows.");
  if (quotation.columns.length > 8) errors.push("Quotation Abstract cannot exceed 8 columns.");
  const width = quotation.columns.reduce((sum, column) => sum + column.width, 0);
  if (width > 100) errors.push("Column widths exceed the printable area.");
  return errors;
}

export function rowAmount(row: QuoteRow, quotation: Pick<Quotation, "columns">): Decimal | null {
  const quantityColumn = quotation.columns.find((column) => column.role === "quantity");
  const rateColumn = quotation.columns.find((column) => column.role === "rate");
  if (!quantityColumn || !rateColumn) return null;

  const quantityRaw = row.cells[quantityColumn.id]?.value ?? "";
  const rateRaw = row.cells[rateColumn.id]?.value ?? "";
  if (isSpecial(quantityRaw) || isSpecial(rateRaw)) return new Decimal(0);

  const quantity = parseDecimal(quantityRaw);
  const rate = parseDecimal(rateRaw);
  if (!quantity || !rate) return null;
  if (quantity.isNegative() || rate.isNegative()) return null;
  return money(quantity.times(rate));
}

export function calculateTotals(quotation: Pick<Quotation, "rows" | "columns" | "financialConfig">): QuoteTotals {
  let subtotal = new Decimal(0);
  const incompletePricing: string[] = [];

  quotation.rows.forEach((row, index) => {
    const amount = rowAmount(row, quotation);
    const descriptionColumn = quotation.columns.find((column) => column.role === "description");
    const description = descriptionColumn ? row.cells[descriptionColumn.id]?.value : "";
    const rateColumn = quotation.columns.find((column) => column.role === "rate");
    const rateValue = rateColumn ? row.cells[rateColumn.id]?.value ?? "" : "";

    if (amount === null) {
      if (!quotation.financialConfig.allowUnpricedProposal && !isSpecial(rateValue)) {
        incompletePricing.push(description || `Row ${index + 1}`);
      }
      return;
    }
    subtotal = subtotal.plus(amount);
  });

  const discount = parseDecimal(quotation.financialConfig.discountAmount) ?? new Decimal(0);
  const taxable = Decimal.max(subtotal.minus(discount), 0);
  const taxes = quotation.financialConfig.taxesEnabled
    ? quotation.financialConfig.taxes.map((tax) => {
        const rate = parseDecimal(tax.ratePercent) ?? new Decimal(0);
        return { label: tax.label, amount: money(taxable.times(rate).dividedBy(100)).toFixed(2) };
      })
    : [];
  const taxTotal = taxes.reduce((sum, tax) => sum.plus(tax.amount), new Decimal(0));

  return {
    subtotal: money(subtotal).toFixed(2),
    discount: money(discount).toFixed(2),
    taxable: money(taxable).toFixed(2),
    taxes,
    grandTotal: money(taxable.plus(taxTotal)).toFixed(2),
    incompletePricing
  };
}

export function validateForIssue(quotation: Quotation): string[] {
  const errors = validateRows(quotation);
  if (!quotation.customerId) errors.push("Customer is required.");
  if (!quotation.quoteNumber) errors.push("Quote number is required.");
  if (!quotation.date) errors.push("Date is required.");
  if (!quotation.panel.trim()) errors.push("Panel/product name is required.");
  if (!quotation.projectType.trim()) errors.push("Project type is required.");

  quotation.rows.forEach((row, rowIndex) => {
    quotation.columns.forEach((column) => {
      const cell = row.cells[column.id];
      if ((column.role === "quantity" || column.role === "rate") && cell?.value) {
        const parsed = parseDecimal(cell.value);
        if (!parsed && !isSpecial(cell.value)) errors.push(`Row ${rowIndex + 1} has invalid ${column.header}.`);
        if (parsed?.isNegative()) errors.push(`Row ${rowIndex + 1} has unsupported negative ${column.header}.`);
      }
    });
  });

  for (const section of quotation.sections) {
    if (!section.enabled || section.kind !== "specifications") continue;
    for (const group of section.specGroups ?? []) {
      if (!group.title.trim()) errors.push(`Technical specifications: a group name is missing in ${section.title}.`);
      for (const row of group.rows) {
        if (!row.pairs.length) errors.push(`Technical specifications: an empty row exists in ${group.title || section.title}.`);
        for (const pair of row.pairs) {
          if (!pair.label.trim() || !pair.value.trim()) {
            errors.push(`Technical specifications: each pair in ${group.title || section.title} requires a label and a value.`);
          }
        }
      }
    }
  }

  const totals = calculateTotals(quotation);
  if (totals.incompletePricing.length > 0) {
    errors.push(`Incomplete pricing: ${totals.incompletePricing.join(", ")}.`);
  }
  return errors;
}
