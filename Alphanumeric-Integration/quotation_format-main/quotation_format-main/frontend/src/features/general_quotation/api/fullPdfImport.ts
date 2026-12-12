
import type {
  ProductLine,
  QuotationAbstractLine,
  QuotationData,
  QuotationTerm,
} from "../types/quotation";

import {
  apiUrl,
  generalFetch,
} from "../utils/apiBase";


/* =========================================================
   TYPES
========================================================= */

export interface FullQuotationImportMeta {
  pageCount: number;
  tablesFound: number;
  productTablesFound: number;
  pagesWithText: number;
  abstractCount: number;
  termCount: number;
}


export interface FullQuotationImportTotals {
  subtotal: number;
  gstRate: number;
  gstAmount: number;
  grandTotal: number;
}


export interface FullQuotationExtractedData {
  company: Partial<
    QuotationData["company"]
  >;

  customer: Partial<
    QuotationData["customer"]
  >;

  quote: Partial<
    QuotationData["quote"]
  >;

  project: Partial<
    QuotationData["project"]
  >;

  abstractItems: QuotationAbstractLine[];

  products: ProductLine[];

  notes: string;

  terms: QuotationTerm[];

  termsAndConditions: string;
}


export interface FullQuotationImportResponse {
  success: boolean;

  quotation: FullQuotationExtractedData;

  totals: FullQuotationImportTotals;

  warnings: string[];

  meta: FullQuotationImportMeta;
}


/* =========================================================
   NORMALIZE ABSTRACT ITEMS
========================================================= */

const normalizeAbstractItem = (
  item: any,
  index: number
): QuotationAbstractLine => ({
  id: String(
    item?.id ||
      `import-part-${index + 1}`
  ),

  description: String(
    item?.description || ""
  ).trim(),

  price:
    Number(item?.price || 0) || 0,
});


/* =========================================================
   NORMALIZE PRODUCTS
========================================================= */

const normalizeProduct = (
  product: any,
  index: number
): ProductLine => ({
  id: String(
    product?.id ||
      `import-product-${index + 1}`
  ),

  modelNumber: String(
    product?.modelNumber ||
      product?.model_number ||
      ""
  ).trim(),

  imageDataUrl: "",

  abstractItemId: String(
    product?.abstractItemId || ""
  ).trim(),

  description: String(
    product?.description || ""
  ).trim(),

  unit:
    String(
      product?.unit || "Nos"
    ).trim() || "Nos",

  quantity:
    Number(
      product?.quantity ?? 1
    ) || 1,

  unitPrice:
    Number(
      product?.unitPrice ??
        product?.unit_price ??
        0
    ) || 0,

  gstRate:
    Number(
      product?.gstRate ?? 18
    ) || 0,

  customValues:
    product?.customValues &&
    typeof product.customValues === "object"
      ? product.customValues
      : {},
});


/* =========================================================
   NORMALIZE TERMS
========================================================= */

const normalizeTerm = (
  term: any,
  index: number
): QuotationTerm => ({
  id: String(
    term?.id ||
      `import-term-${index + 1}`
  ),

  text: String(
    term?.text || ""
  ).trim(),

  selected:
    term?.selected !== false,

  isCustom:
    term?.isCustom !== false,
});


/* =========================================================
   IMPORT FULL QUOTATION PDF
========================================================= */

export async function importFullQuotationPdf(
  file: File
): Promise<FullQuotationImportResponse> {
  const formData = new FormData();

  formData.append("file", file);

  // apiUrl maps the original API path to:
  // /api/general/quotation/import-full-pdf
  //
  // generalFetch automatically attaches
  // the current Clerk authentication token.

  const response = await generalFetch(
    apiUrl("/api/quotation/import-full-pdf"),
    {
      method: "POST",
      body: formData,
    }
  );

  if (!response.ok) {
    let message =
      `Full quotation import failed (${response.status}).`;

    try {
      const body = await response.json();

      if (typeof body?.detail === "string") {
        message = body.detail;
      } else if (
        typeof body?.message === "string"
      ) {
        message = body.message;
      }
    } catch {
      // Preserve fallback error message.
    }

    throw new Error(message);
  }

  const payload = await response.json();

  const quotation = payload?.quotation || {};


  /* =========================================================
     ABSTRACT ITEMS
  ========================================================= */

  const abstractItems: QuotationAbstractLine[] =
    Array.isArray(quotation.abstractItems)
      ? quotation.abstractItems.map(
          normalizeAbstractItem
        )
      : [];


  /* =========================================================
     PRODUCTS
  ========================================================= */

  const products: ProductLine[] =
    Array.isArray(quotation.products)
      ? quotation.products.map(
          normalizeProduct
        )
      : [];


  /* =========================================================
     TERMS AND CONDITIONS
  ========================================================= */

  const terms: QuotationTerm[] =
    Array.isArray(quotation.terms)
      ? quotation.terms.map(
          normalizeTerm
        )
      : [];


  /* =========================================================
     RETURN NORMALIZED QUOTATION
  ========================================================= */

  return {
    success: payload?.success !== false,

    quotation: {
      company:
        quotation.company &&
        typeof quotation.company === "object"
          ? quotation.company
          : {},

      customer:
        quotation.customer &&
        typeof quotation.customer === "object"
          ? quotation.customer
          : {},

      quote:
        quotation.quote &&
        typeof quotation.quote === "object"
          ? quotation.quote
          : {},

      project:
        quotation.project &&
        typeof quotation.project === "object"
          ? quotation.project
          : {},

      abstractItems,

      products,

      notes: String(
        quotation.notes || ""
      ),

      terms,

      termsAndConditions: String(
        quotation.termsAndConditions || ""
      ),
    },

    totals: {
      subtotal:
        Number(
          payload?.totals?.subtotal ?? 0
        ) || 0,

      gstRate:
        Number(
          payload?.totals?.gstRate ?? 0
        ) || 0,

      gstAmount:
        Number(
          payload?.totals?.gstAmount ?? 0
        ) || 0,

      grandTotal:
        Number(
          payload?.totals?.grandTotal ?? 0
        ) || 0,
    },

    warnings: Array.isArray(payload?.warnings)
      ? payload.warnings
          .map((warning: unknown) =>
            String(warning ?? "").trim()
          )
          .filter(Boolean)
      : [],

    meta: {
      pageCount:
        Number(
          payload?.meta?.pageCount ?? 0
        ) || 0,

      tablesFound:
        Number(
          payload?.meta?.tablesFound ?? 0
        ) || 0,

      productTablesFound:
        Number(
          payload?.meta?.productTablesFound ?? 0
        ) || 0,

      pagesWithText:
        Number(
          payload?.meta?.pagesWithText ?? 0
        ) || 0,

      abstractCount:
        Number(
          payload?.meta?.abstractCount ??
            abstractItems.length
        ) || abstractItems.length,

      termCount:
        Number(
          payload?.meta?.termCount ??
            terms.length
        ) || terms.length,
    },
  };
}
