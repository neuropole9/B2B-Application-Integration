
import {
  apiUrl,
  generalFetch,
} from "../utils/apiBase";


/* =========================================================
   IMPORTED PRODUCT TYPES
========================================================= */

export interface ImportedPdfProduct {
  modelNumber: string;
  description: string;
  unit: string;
  quantity: number;
  unitPrice: number;
  extraValues: Record<string, string | number>;
}

// Preserve compatibility with the original
// General Quotation builder.
export type ImportedProduct = ImportedPdfProduct;

export type PdfImportProduct = ImportedPdfProduct;


export interface PdfImportMeta {
  pageCount: number;
  tablesFound: number;
  productTablesFound?: number;
  pagesWithText: number;
  extraHeaders?: string[];
}


export interface PdfImportResponse {
  success: boolean;
  productCount: number;
  products: ImportedPdfProduct[];
  warnings: string[];
  meta: PdfImportMeta;
}


/* =========================================================
   NORMALIZE CUSTOM COLUMN VALUES
========================================================= */

const normalizeExtraValues = (
  value: unknown
): Record<string, string | number> => {
  if (
    !value ||
    typeof value !== "object" ||
    Array.isArray(value)
  ) {
    return {};
  }

  return Object.fromEntries(
    Object.entries(
      value as Record<string, unknown>
    ).map(([key, rawValue]) => [
      String(key).trim(),
      typeof rawValue === "number"
        ? rawValue
        : String(rawValue ?? "").trim(),
    ])
  );
};


/* =========================================================
   NORMALIZE IMPORTED PRODUCTS
========================================================= */

const normalizeProduct = (
  product: any
): ImportedPdfProduct => ({
  modelNumber: String(
    product?.modelNumber ??
      product?.model_number ??
      product?.model ??
      ""
  ).trim(),

  description: String(
    product?.description ??
      product?.name ??
      ""
  ).trim(),

  unit:
    String(
      product?.unit ?? "Nos"
    ).trim() || "Nos",

  quantity:
    Number(
      product?.quantity ??
        product?.qty ??
        1
    ) || 1,

  unitPrice:
    Number(
      product?.unitPrice ??
        product?.unit_price ??
        product?.price ??
        product?.rate ??
        0
    ) || 0,

  extraValues: normalizeExtraValues(
    product?.extraValues ??
      product?.extra_values
  ),
});


/* =========================================================
   IMPORT PRODUCT BOQ PDF
========================================================= */

export async function importQuotationPdf(
  file: File
): Promise<PdfImportResponse> {
  const formData = new FormData();

  formData.append("file", file);

  // Uses the existing Clerk session.
  // apiUrl maps this to:
  // /api/general/quotation/import-pdf
  const response = await generalFetch(
    apiUrl("/api/quotation/import-pdf"),
    {
      method: "POST",
      body: formData,
    }
  );

  if (!response.ok) {
    let message =
      `PDF import failed (${response.status}).`;

    try {
      const errorText = await response.text();

      if (errorText.trim()) {
        const body = JSON.parse(errorText);

        if (typeof body?.detail === "string") {
          message = body.detail;
        } else if (
          typeof body?.message === "string"
        ) {
          message = body.message;
        }
      }
    } catch {
      // Preserve HTTP-status fallback.
    }

    throw new Error(message);
  }

  const responseText = await response.text();

  if (!responseText.trim()) {
    throw new Error(
      "The PDF import server returned an empty response."
    );
  }

  let payload: any;

  try {
    payload = JSON.parse(responseText);
  } catch {
    throw new Error(
      `The PDF import server returned an invalid response (${response.status}).`
    );
  }

  const products: ImportedPdfProduct[] =
    Array.isArray(payload?.products)
      ? payload.products.map(normalizeProduct)
      : [];

  const warnings = Array.isArray(payload?.warnings)
    ? payload.warnings
        .map((warning: unknown) =>
          String(warning ?? "").trim()
        )
        .filter(Boolean)
    : [];

  return {
    success: payload?.success !== false,

    productCount:
      Number(
        payload?.productCount ??
          products.length
      ) || products.length,

    products,

    warnings,

    meta: {
      pageCount:
        Number(payload?.meta?.pageCount ?? 0) || 0,

      tablesFound:
        Number(payload?.meta?.tablesFound ?? 0) || 0,

      productTablesFound:
        Number(
          payload?.meta?.productTablesFound ?? 0
        ) || 0,

      pagesWithText:
        Number(
          payload?.meta?.pagesWithText ?? 0
        ) || 0,

      extraHeaders: Array.isArray(
        payload?.meta?.extraHeaders
      )
        ? payload.meta.extraHeaders
            .map((header: unknown) =>
              String(header ?? "").trim()
            )
            .filter(Boolean)
        : [],
    },
  };
}
