
import type {
  QuotationData,
} from "../types/quotation";

import {
  apiUrl,
  generalFetch,
} from "./apiBase";


/* =========================================================
   TYPES
========================================================= */

export interface GeneratedQuotationPdf {
  blob: Blob;
  fileName: string;
}

export type QuotationSaveStatus =
  | "DRAFT"
  | "SAVED";

export interface QuotationSummary {
  id: number;
  status: QuotationSaveStatus;
  quoteNumber: string;
  customerName: string;
  customerCompany: string;
  projectName: string;
  quoteDate: string;
  ownerUserId: string | null;
  createdByName: string | null;
  createdByEmail: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface SavedQuotation
  extends QuotationSummary {
  data: QuotationData;
}

export interface QuotationListResponse {
  items: QuotationSummary[];
  total: number;
}

export interface SaveQuotationOptions {
  status: QuotationSaveStatus;
  data: QuotationData;
}

export interface ListQuotationsOptions {
  q?: string;
  status?: QuotationSaveStatus;
  limit?: number;
}

export type ClerkSessionToken =
  | string
  | null
  | undefined;


/* =========================================================
   AUTHENTICATED REQUESTS
========================================================= */

async function authenticatedRequest(
  path: string,
  options: RequestInit = {},
  token?: ClerkSessionToken
): Promise<Response> {
  const headers = new Headers(options.headers);

  const cleanToken = token?.trim();

  if (cleanToken) {
    headers.set(
      "Authorization",
      `Bearer ${cleanToken}`
    );

    return fetch(apiUrl(path), {
      ...options,
      headers,
    });
  }

  // Uses the active Clerk token registered
  // by GeneralWorkspace.
  return generalFetch(
    apiUrl(path),
    {
      ...options,
      headers,
    }
  );
}


/* =========================================================
   ERROR HANDLING
========================================================= */

async function readApiError(
  response: Response,
  fallback: string
): Promise<string> {
  try {
    const responseText = await response.text();

    if (!responseText.trim()) {
      return `${fallback} (${response.status})`;
    }

    let payload: unknown;

    try {
      payload = JSON.parse(responseText);
    } catch {
      return `${fallback} (${response.status})`;
    }

    if (
      payload &&
      typeof payload === "object" &&
      "detail" in payload
    ) {
      const detail = (
        payload as { detail?: unknown }
      ).detail;

      if (typeof detail === "string") {
        return detail;
      }

      if (Array.isArray(detail)) {
        const messages = detail
          .map((item: unknown) => {
            if (typeof item === "string") {
              return item;
            }

            if (
              item &&
              typeof item === "object" &&
              "msg" in item
            ) {
              return String(
                (item as { msg?: unknown }).msg ?? ""
              );
            }

            return String(item);
          })
          .filter(Boolean);

        if (messages.length > 0) {
          return messages.join("\n");
        }
      }
    }

    return `${fallback} (${response.status})`;
  } catch {
    return `${fallback} (${response.status})`;
  }
}


/* =========================================================
   GENERATE PDF / PREVIEW
========================================================= */

export async function generateQuotationPdf(
  data: QuotationData
): Promise<GeneratedQuotationPdf> {
  const response = await authenticatedRequest(
    "/api/quotation/pdf",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    }
  );

  if (!response.ok) {
    throw new Error(
      await readApiError(
        response,
        "Unable to generate General Quotation PDF."
      )
    );
  }

  const blob = await response.blob();

  if (blob.size === 0) {
    throw new Error(
      "The generated PDF is empty."
    );
  }

  const disposition =
    response.headers.get(
      "content-disposition"
    ) || "";

  const utfFileNameMatch = disposition.match(
    /filename\*=UTF-8''([^;]+)/i
  );

  const normalFileNameMatch = disposition.match(
    /filename="?([^";]+)"?/i
  );

  let fileName = `${
    data.quote.quoteNumber || "quotation"
  }.pdf`;

  if (utfFileNameMatch?.[1]) {
    try {
      fileName = decodeURIComponent(
        utfFileNameMatch[1]
      );
    } catch {
      fileName = utfFileNameMatch[1];
    }
  } else if (normalFileNameMatch?.[1]) {
    fileName = normalFileNameMatch[1];
  }

  return {
    blob,
    fileName,
  };
}


/* =========================================================
   DOWNLOAD PDF
========================================================= */

export async function downloadQuotationPdf(
  data: QuotationData
): Promise<void> {
  const {
    blob,
    fileName,
  } = await generateQuotationPdf(data);

  const objectUrl = URL.createObjectURL(blob);

  try {
    const anchor = document.createElement("a");

    anchor.href = objectUrl;
    anchor.download = fileName;

    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}


/* =========================================================
   CREATE QUOTATION / SAVE DRAFT
========================================================= */

export async function createQuotation(
  options: SaveQuotationOptions,
  token?: ClerkSessionToken
): Promise<SavedQuotation> {
  const response = await authenticatedRequest(
    "/api/quotations",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        status: options.status,
        data: options.data,
      }),
    },
    token
  );

  if (!response.ok) {
    throw new Error(
      await readApiError(
        response,
        "Unable to save General Quotation."
      )
    );
  }

  return (await response.json()) as SavedQuotation;
}


/* =========================================================
   LIST SAVED QUOTATIONS
========================================================= */

export async function listQuotations(
  options: ListQuotationsOptions = {},
  token?: ClerkSessionToken
): Promise<QuotationListResponse> {
  const params = new URLSearchParams();

  const search = options.q?.trim();

  if (search) {
    params.set("q", search);
  }

  if (options.status) {
    params.set("status", options.status);
  }

  if (typeof options.limit === "number") {
    params.set("limit", String(options.limit));
  }

  const query = params.toString();

  const path = query
    ? `/api/quotations?${query}`
    : "/api/quotations";

  const response = await authenticatedRequest(
    path,
    {
      method: "GET",
    },
    token
  );

  if (!response.ok) {
    throw new Error(
      await readApiError(
        response,
        "Unable to load General Quotations."
      )
    );
  }

  return (
    await response.json()
  ) as QuotationListResponse;
}


/* =========================================================
   GET SINGLE QUOTATION
========================================================= */

export async function getQuotation(
  quotationId: number,
  token?: ClerkSessionToken
): Promise<SavedQuotation> {
  const response = await authenticatedRequest(
    `/api/quotations/${quotationId}`,
    {
      method: "GET",
    },
    token
  );

  if (!response.ok) {
    throw new Error(
      await readApiError(
        response,
        "Unable to load General Quotation."
      )
    );
  }

  return (await response.json()) as SavedQuotation;
}


/* =========================================================
   UPDATE EXISTING QUOTATION
========================================================= */

export async function updateQuotation(
  quotationId: number,
  options: SaveQuotationOptions,
  token?: ClerkSessionToken
): Promise<SavedQuotation> {
  const response = await authenticatedRequest(
    `/api/quotations/${quotationId}`,
    {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        status: options.status,
        data: options.data,
      }),
    },
    token
  );

  if (!response.ok) {
    throw new Error(
      await readApiError(
        response,
        "Unable to update General Quotation."
      )
    );
  }

  return (await response.json()) as SavedQuotation;
}


/* =========================================================
   DELETE QUOTATION
========================================================= */

export async function deleteQuotation(
  quotationId: number,
  token?: ClerkSessionToken
): Promise<void> {
  const response = await authenticatedRequest(
    `/api/quotations/${quotationId}`,
    {
      method: "DELETE",
    },
    token
  );

  if (!response.ok) {
    throw new Error(
      await readApiError(
        response,
        "Unable to delete General Quotation."
      )
    );
  }
}
