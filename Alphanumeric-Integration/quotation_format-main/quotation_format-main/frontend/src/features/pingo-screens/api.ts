import type { AppState, Quotation, QuoteTotals } from "./domain/types";

type TokenGetter = () => Promise<string | null>;

const API_BASE = "/api/pingo-screens";

export interface PingoScreensApi {
  getWorkspace: () => Promise<AppState>;
  saveWorkspace: (state: AppState) => Promise<AppState>;
  deleteQuotation: (quotationId: string) => Promise<void>;
  issueQuotation: (
    quotation: Quotation,
    company: AppState["company"],
    totals: QuoteTotals,
    pdfBase64: string,
  ) => Promise<{ quotation: Quotation; storage_path: string }>;
  downloadIssuedPdf: (quotationId: string) => Promise<Blob>;
}

export function createPingoScreensApi(getToken: TokenGetter): PingoScreensApi {
  let saveQueue = Promise.resolve();

  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const token = await getToken();
    if (!token) {
      throw new Error("Your Clerk session is unavailable. Please sign in again.");
    }

    const headers = new Headers(init.headers);
    headers.set("Authorization", `Bearer ${token}`);
    if (init.body && !(init.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }

    const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
    if (!response.ok) {
      let detail = `Request failed (${response.status}).`;
      try {
        const body = await response.json();
        detail = typeof body.detail === "string" ? body.detail : detail;
      } catch {
        // Keep the HTTP status when the server does not return JSON.
      }
      throw new Error(detail);
    }
    if (response.status === 204) return undefined as T;
    return response.json() as Promise<T>;
  }

  async function downloadIssuedPdf(quotationId: string): Promise<Blob> {
    const token = await getToken();
    if (!token) {
      throw new Error("Your Clerk session is unavailable. Please sign in again.");
    }
    const response = await fetch(
      `${API_BASE}/quotations/${encodeURIComponent(quotationId)}/pdf`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
    if (!response.ok) {
      throw new Error(`Could not download the issued PDF (${response.status}).`);
    }
    return response.blob();
  }

  return {
    getWorkspace: () => request<AppState>("/workspace"),
    saveWorkspace: (state) => {
      const snapshot = JSON.parse(JSON.stringify(state)) as AppState;
      const save = saveQueue.then(() =>
        request<AppState>("/workspace", {
          method: "PUT",
          body: JSON.stringify(snapshot),
        }),
      );
      saveQueue = save.then(() => undefined, () => undefined);
      return save;
    },
    deleteQuotation: (quotationId) =>
      request<void>(`/quotations/${encodeURIComponent(quotationId)}`, {
        method: "DELETE",
      }),
    issueQuotation: (quotation, company, totals, pdfBase64) =>
      request<{ quotation: Quotation; storage_path: string }>(
        `/quotations/${encodeURIComponent(quotation.id)}/issue`,
        {
        method: "POST",
        body: JSON.stringify({ quotation, company, totals, pdf_base64: pdfBase64 }),
        },
      ),
    downloadIssuedPdf,
  };
}
