
import type {
  ProductLine,
  QuotationColumn,
} from "../types/quotation";
import Decimal from "decimal.js";


/* =========================================================
   GST RATES
========================================================= */

export const GST_RATES = [
  0,
  5,
  12,
  18,
  28,
] as const;

const INDIAN_GROUPED_NUMBER = /^-?(?:\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$/;

export function parseNumericValue(value: unknown): number | undefined {
  if (typeof value === "number") {
    return Number.isFinite(value) ? value : undefined;
  }
  if (typeof value !== "string") return undefined;
  const text = value.trim();
  if (!text) return undefined;
  const normalized = text.includes(",")
    ? INDIAN_GROUPED_NUMBER.test(text)
      ? text.replace(/,/g, "")
      : undefined
    : text;
  if (normalized === undefined) return undefined;
  const parsed = Number(normalized);
  return Number.isFinite(parsed) ? parsed : undefined;
}

export function calculatedColumnValue(
  product: ProductLine,
  column: QuotationColumn,
  columns: QuotationColumn[],
): number {
  if (
    column.calculationType !== "unitCostQty" ||
    column.calculationRole !== "totalCost"
  ) {
    return 0;
  }
  const unitColumn = columns.find(
    candidate =>
      candidate.id === column.linkedColumnId &&
      candidate.calculationType === "unitCostQty" &&
      candidate.calculationRole === "unitCost" &&
      candidate.linkedColumnId === column.id,
  );
  if (!unitColumn) return 0;
  const unitCost = Math.max(
    0,
    parseNumericValue(product.customValues?.[unitColumn.id]) ?? 0,
  );
  const quantity = Math.max(
    0,
    parseNumericValue(product.quantity) ?? 0,
  );
  return new Decimal(unitCost).mul(quantity).toNumber();
}

export function normalizeLegacyCostPairs(columns: QuotationColumn[]) {
  const normalizeBase = (label: string) =>
    label
      .trim()
      .replace(/[_-]+/g, " ")
      .replace(/\s+/g, " ")
      .toLowerCase();
  const unitColumns = new Map<string, QuotationColumn[]>();
  const totalColumns = new Map<string, QuotationColumn[]>();

  for (const column of columns) {
    if (!column.kind.startsWith("custom")) continue;
    const label = normalizeBase(column.label);
    const unitMatch = label.match(/^(.+?)\s+unit\s+cost$/);
    const totalMatch = label.match(/^(.+?)\s+total\s+cost$/);
    const match = unitMatch ?? totalMatch;
    if (!match) continue;

    const groups = unitMatch ? unitColumns : totalColumns;
    groups.set(match[1], [...(groups.get(match[1]) ?? []), column]);
  }

  const links = new Map<string, {
    role: "unitCost" | "totalCost";
    linkedColumnId: string;
  }>();
  for (const [base, units] of unitColumns) {
    const totals = totalColumns.get(base) ?? [];
    if (units.length !== 1 || totals.length !== 1) continue;
    const unitColumn = units[0];
    const totalColumn = totals[0];
    if (unitColumn.id === totalColumn.id) continue;
    links.set(unitColumn.id, {
      role: "unitCost",
      linkedColumnId: totalColumn.id,
    });
    links.set(totalColumn.id, {
      role: "totalCost",
      linkedColumnId: unitColumn.id,
    });
  }

  let migrated = false;
  const normalizedColumns = columns.map(column => {
    const link = links.get(column.id);
    if (!link) return column;
    const includeInAmount = link.role === "unitCost"
      ? false
      : column.calculationRole === "totalCost"
        ? column.includeInAmount ?? true
        : true;
    const changed =
      column.kind !== "customCurrency" ||
      column.calculationType !== "unitCostQty" ||
      column.calculationRole !== link.role ||
      column.linkedColumnId !== link.linkedColumnId ||
      column.includeInAmount !== includeInAmount;
    if (!changed) return column;
    migrated = true;
    return {
      ...column,
      kind: "customCurrency" as const,
      calculationType: "unitCostQty" as const,
      calculationRole: link.role,
      linkedColumnId: link.linkedColumnId,
      includeInAmount,
    };
  });
  return { columns: migrated ? normalizedColumns : columns, migrated };
}


/* =========================================================
   PRODUCT BASE AMOUNT
========================================================= */

export function lineBase(
  product: ProductLine,
  columns: QuotationColumn[] = [],
  includeRateInAmount = true,
): number {
  // A manually entered amount overrides Qty × Rate.
  // Otherwise calculate the amount automatically.

  if (
    product.amount !== null &&
    product.amount !== undefined
  ) {
    return Math.max(
      0,
      Number(product.amount) || 0
    );
  }

  const quantity = new Decimal(Math.max(0, parseNumericValue(product.quantity) ?? 0));
  let total = includeRateInAmount
    ? quantity.mul(Math.max(0, parseNumericValue(product.unitPrice) ?? 0))
    : new Decimal(0);

  for (const column of columns) {
    if (column.includeInAmount !== true) continue;

    if (column.calculationType === "unitCostQty") {
      if (column.calculationRole !== "totalCost") continue;
      total = total.plus(calculatedColumnValue(product, column, columns));
      continue;
    }

    if (column.kind === "customNumber" || column.kind === "customCurrency") {
      total = total.plus(
        Math.max(0, parseNumericValue(product.customValues?.[column.id]) ?? 0),
      );
    }
  }

  return total.toNumber();
}


/* =========================================================
   PRODUCT GST
========================================================= */

export function lineTax(
  product: ProductLine,
  columns: QuotationColumn[] = [],
  includeRateInAmount = true,
): number {
  const gstRate = Math.max(
    0,
    Number(product.gstRate) || 0
  );

  return lineBase(product, columns, includeRateInAmount) * (gstRate / 100);
}


/* =========================================================
   PRODUCT TOTAL
========================================================= */

export function lineTotal(
  product: ProductLine,
  columns: QuotationColumn[] = [],
  includeRateInAmount = true,
): number {
  return lineBase(product, columns, includeRateInAmount) +
    lineTax(product, columns, includeRateInAmount);
}


/* =========================================================
   QUOTATION TOTALS
========================================================= */

export function calculateTotals(
  products: ProductLine[],
  columns: QuotationColumn[] = [],
  includeRateInAmount = true,
): {
  subtotal: number;
  gstByRate: Record<number, number>;
  gstTotal: number;
  grandTotal: number;
} {
  const subtotal = products.reduce(
    (sum, product) =>
      sum + lineBase(product, columns, includeRateInAmount),
    0
  );

  const gstByRate = products.reduce<
    Record<number, number>
  >((result, product) => {
    const rate =
      Number(product.gstRate) || 0;

    if (rate > 0) {
      result[rate] =
        (result[rate] || 0) +
        lineTax(product, columns, includeRateInAmount);
    }

    return result;
  }, {});

  const gstTotal = Object.values(
    gstByRate
  ).reduce(
    (sum, value) => sum + value,
    0
  );

  return {
    subtotal,
    gstByRate,
    gstTotal,
    grandTotal: subtotal + gstTotal,
  };
}


/* =========================================================
   INDIAN CURRENCY FORMAT
========================================================= */

export function formatCurrency(
  value: number
): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(
    Number.isFinite(value) ? value : 0
  );
}
