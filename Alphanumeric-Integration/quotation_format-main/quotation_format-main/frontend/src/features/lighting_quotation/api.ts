
import type { LightingQuotation } from "./types";

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8002"
).replace(/\/$/, "");

export type LightingRecord = LightingQuotation & {
  id: string;
  created_by?: string | null;
  created_at?: string;
  updated_at?: string;
};

export type GetToken = () => Promise<string | null>;

async function request<T>(
  path: string,
  getToken: GetToken,
  options: RequestInit = {}
): Promise<T> {
  const token = await getToken();

  if (!token) {
    throw new Error(
      "Please sign in to save Lighting quotations."
    );
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
        ...options.headers,
      },
    });
  } catch {
    throw new Error(
      "Cannot connect to the backend. Check that FastAPI is running."
    );
  }

  if (!response.ok) {
    let message = `Request failed (${response.status}).`;

    try {
      const body = await response.json();

      if (typeof body.detail === "string") {
        message = body.detail;
      } else if (Array.isArray(body.detail)) {
        message = body.detail
          .map(
            (item: { msg?: string }) =>
              item.msg || "Invalid field"
          )
          .join("; ");
      }
    } catch {
      // Keep the original HTTP error message.
    }

    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

function validateImages(
  quotation: LightingQuotation
): void {
  const references = [
    quotation.cover_image,
    quotation.closing_image,
    quotation.signature_image,
    ...quotation.products.flatMap((product) => [
      product.image_1,
      product.image_2,
    ]),
  ];

  for (const reference of references) {
    if (
      reference &&
      !reference.startsWith("lighting/")
    ) {
      throw new Error(
        "Images are not uploaded to the server yet. " +
        "Remove the selected images before saving. " +
        "Permanent image uploads must be implemented separately."
      );
    }
  }
}

function quotationPayload(
  quotation: LightingQuotation
) {
  validateImages(quotation);

  return {
    quotation_number: quotation.quotation_number,
    quotation_date: quotation.quotation_date,
    customer: quotation.customer,
    cover_image: quotation.cover_image,
    closing_image: quotation.closing_image,
    products: quotation.products.map((product) => ({
      ...product,
      total: product.quantity * product.unit_price,
    })),
    commercial: quotation.commercial,
    terms_and_conditions: quotation.terms_and_conditions,
    bank_details: quotation.bank_details,
    signature_image: quotation.signature_image,
    status: quotation.status,
  };
}

export function listLightingQuotations(
  getToken: GetToken
) {
  return request<LightingRecord[]>(
    "/api/lighting-quotations",
    getToken
  );
}

export function createLightingQuotation(
  quotation: LightingQuotation,
  getToken: GetToken
) {
  return request<LightingRecord>(
    "/api/lighting-quotations",
    getToken,
    {
      method: "POST",
      body: JSON.stringify(
        quotationPayload(quotation)
      ),
    }
  );
}

export function updateLightingQuotation(
  id: string,
  quotation: LightingQuotation,
  getToken: GetToken
) {
  return request<LightingRecord>(
    `/api/lighting-quotations/${encodeURIComponent(id)}`,
    getToken,
    {
      method: "PUT",
      body: JSON.stringify(
        quotationPayload(quotation)
      ),
    }
  );
}

// ============================================================
// PDF PREVIEW LOADING SCREEN
// ============================================================

function showPdfLoadingScreen(
  previewTab: Window
): void {
  // Static HTML only. No quotation or user data is injected.
  previewTab.document.open();

  previewTab.document.write(`
    <!doctype html>
    <html lang="en">
      <head>
        <meta charset="utf-8">
        <meta
          name="viewport"
          content="width=device-width, initial-scale=1"
        >
        <title>Preparing Lighting Quotation</title>
        <style>
          * {
            box-sizing: border-box;
          }

          body {
            margin: 0;
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            background: #f5f7fb;
            font-family: Arial, sans-serif;
            color: #183f76;
          }

          .preview-loader {
            width: min(420px, calc(100% - 40px));
            padding: 45px 28px;
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 16px;
            text-align: center;
            box-shadow: 0 12px 35px rgba(15, 23, 42, 0.06);
          }

          .spinner {
            width: 46px;
            height: 46px;
            border-radius: 50%;
            border: 4px solid #dbe5f2;
            border-top-color: #183f76;
            margin: 0 auto 25px;
            animation: spin 0.9s linear infinite;
          }

          h2 {
            font-size: 20px;
            margin: 0 0 12px;
          }

          p {
            margin: 0;
            color: #64748b;
            font-size: 14px;
            line-height: 1.6;
          }

          @keyframes spin {
            to {
              transform: rotate(360deg);
            }
          }

          @media (prefers-reduced-motion: reduce) {
            .spinner {
              animation: none;
            }
          }
        </style>
      </head>
      <body>
        <main class="preview-loader" role="status">
          <div class="spinner" aria-hidden="true"></div>
          <h2>Generating Lighting Quotation</h2>
          <p>
            Preparing your PDF and processing product images.
            The preview will open automatically when ready.
          </p>
        </main>
      </body>
    </html>
  `);

  previewTab.document.close();
}

// ============================================================
// PDF ERROR HANDLING
// ============================================================

async function readPdfError(
  response: Response
): Promise<string> {
  let message = `PDF generation failed (${response.status}).`;

  try {
    const body: {
      detail?: string | Array<{ msg?: string }>;
    } = await response.json();

    if (typeof body.detail === "string") {
      message = body.detail;
    } else if (Array.isArray(body.detail)) {
      message = body.detail
        .map(
          (item) =>
            item.msg || "Invalid field"
        )
        .join("; ");
    }
  } catch {
    // Preserve HTTP status message.
  }

  return message;
}

// ============================================================
// PDF PREVIEW / DOWNLOAD
// ============================================================

export async function exportLightingPdf(
  quotation: LightingQuotation,
  getToken: GetToken,
  download: boolean
): Promise<void> {
  // Open the preview tab immediately to satisfy
  // Chrome's popup-blocking rules.
  const previewTab = download
    ? null
    : window.open("", "_blank");

  if (!download && !previewTab) {
    throw new Error(
      "Allow popups for this website to preview the PDF."
    );
  }

  // Instead of leaving an empty about:blank page,
  // show a visible loading screen during generation.
  if (previewTab) {
    try {
      showPdfLoadingScreen(previewTab);
    } catch {
      previewTab.close();
      throw new Error(
        "Unable to initialize the PDF preview tab."
      );
    }
  }

  try {
    const token = await getToken();

    if (!token) {
      throw new Error("Please sign in again.");
    }

    let response: Response;

    try {
      response = await fetch(
        `${API_BASE}/api/lighting-quotations/preview.pdf`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify(quotation),
        }
      );
    } catch {
      throw new Error(
        "Cannot connect to the PDF service. " +
        "Check the FastAPI backend and network connection."
      );
    }

    if (!response.ok) {
      throw new Error(
        await readPdfError(response)
      );
    }

    const blob = await response.blob();

    if (!blob.size) {
      throw new Error(
        "The PDF response was empty."
      );
    }

    const pdfBlob = new Blob(
      [blob],
      { type: "application/pdf" }
    );

    const pdfUrl =
      URL.createObjectURL(pdfBlob);

    const filename =
      quotation.quotation_number
        .trim()
        .replace(/[^a-zA-Z0-9_-]/g, "_")
        .slice(0, 100) ||
      "Lighting_Quotation";

    if (download) {
      const link =
        document.createElement("a");

      link.href = pdfUrl;
      link.download = `${filename}.pdf`;

      document.body.appendChild(link);
      link.click();
      link.remove();

      window.setTimeout(
        () => URL.revokeObjectURL(pdfUrl),
        60000
      );

      return;
    }

    if (previewTab && !previewTab.closed) {
      // Replace the loading screen with the PDF.
      previewTab.location.replace(pdfUrl);
      previewTab.focus();

      // The PDF viewer needs the Blob URL to remain
      // valid while loading and viewing the document.
      //
      // Retain the existing five-minute lifecycle.
      window.setTimeout(
        () => URL.revokeObjectURL(pdfUrl),
        300000
      );
    } else {
      URL.revokeObjectURL(pdfUrl);

      throw new Error(
        "The PDF preview tab was closed before generation completed."
      );
    }
  } catch (error) {
    // Do not leave a stuck loading tab on failure.
    if (previewTab && !previewTab.closed) {
      previewTab.close();
    }

    throw error;
  }
}
