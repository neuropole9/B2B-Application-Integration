import type {
  AssetPurpose,
  AssetResponse,
  CompanySettings,
  DashboardResponse,
  OrderStatus,
  PurchaseOrderDocument,
  PurchaseOrderListResponse,
  PurchaseOrderResponse,
  Supplier,
} from "./types";

const API_BASE = "/api/purchase-orders";

function formatErrorDetail(detail: unknown): string | undefined {
  if (typeof detail === "string") return detail.trim() || undefined;
  if (Array.isArray(detail)) {
    const messages = detail
      .map(formatErrorDetail)
      .filter((message): message is string => Boolean(message));
    return messages.length ? messages.join("; ") : undefined;
  }
  if (typeof detail !== "object" || detail === null) return undefined;

  const record = detail as Record<string, unknown>;
  const message =
    typeof record.msg === "string"
      ? record.msg
      : typeof record.message === "string"
        ? record.message
        : undefined;
  if (message) {
    const location = Array.isArray(record.loc)
      ? record.loc
          .filter(
            (part): part is string | number =>
              typeof part === "string" || typeof part === "number",
          )
          .join(".")
      : "";
    return location ? `${location}: ${message}` : message;
  }

  for (const key of ["detail", "error"]) {
    const nested = formatErrorDetail(record[key]);
    if (nested) return nested;
  }

  const fields = Object.entries(record)
    .map(([key, value]) => {
      const nested = formatErrorDetail(value);
      return nested ? `${key}: ${nested}` : undefined;
    })
    .filter((field): field is string => Boolean(field));
  return fields.length ? fields.join("; ") : JSON.stringify(record);
}

export function formatPurchaseOrderError(
  payload: unknown,
  status: number,
): string {
  const detail =
    typeof payload === "object" &&
    payload !== null &&
    "detail" in payload
      ? payload.detail
      : payload;
  return (
    formatErrorDetail(detail) ??
    `Purchase Order API returned ${status}.`
  );
}

export function createPurchaseOrderApi(
  getToken: () => Promise<string | null>,
) {
  async function request<T>(
    path: string,
    init: RequestInit = {},
  ): Promise<T> {
    const token = await getToken();
    if (!token) throw new Error("Authentication required.");
    const headers = new Headers(init.headers);
    headers.set("Authorization", `Bearer ${token}`);
    if (init.body && !(init.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
    if (init.body && !(init.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }

    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
    });
    const text = await response.text();
    let payload: unknown = text;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = text;
      }
    }
    if (!response.ok) {
      throw new Error(formatPurchaseOrderError(payload, response.status));
    }
    return payload as T;
  }

  async function requestBlob(
    path: string,
    init: RequestInit = {},
  ): Promise<Blob> {
    const token = await getToken();
    if (!token) throw new Error("Authentication required.");
    const headers = new Headers(init.headers);
    headers.set("Authorization", `Bearer ${token}`);
    if (init.body && !(init.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
    const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
    if (!response.ok) {
      const text = await response.text();
      let payload: unknown = text;
      if (text) {
        try {
          payload = JSON.parse(text);
        } catch {
          payload = text;
        }
      }
      throw new Error(formatPurchaseOrderError(payload, response.status));
    }
    return response.blob();
  }

  return {
    defaults: () => request<CompanySettings>("/defaults"),
    dashboard: () => request<DashboardResponse>("/dashboard"),
    settings: () => request<CompanySettings>("/settings"),
    saveSettings: (settings: CompanySettings) =>
      request<CompanySettings>("/settings", {
        method: "PUT",
        body: JSON.stringify(settings),
      }),
    restoreSettings: () =>
      request<CompanySettings>("/settings/restore-defaults", {
        method: "POST",
      }),
    listSuppliers: (search = "", includeInactive = false) => {
      const query = new URLSearchParams({
        search,
        include_inactive: String(includeInactive),
      });
      return request<{ items: Supplier[] }>(`/suppliers?${query}`);
    },
    createSupplier: (supplier: Omit<Supplier, "id" | "isActive" | "createdBy" | "createdAt" | "updatedAt">) =>
      request<Supplier>("/suppliers", {
        method: "POST",
        body: JSON.stringify(supplier),
      }),
    updateSupplier: (
      id: number,
      supplier: Omit<Supplier, "id" | "isActive" | "createdBy" | "createdAt" | "updatedAt">,
    ) =>
      request<Supplier>(`/suppliers/${id}`, {
        method: "PATCH",
        body: JSON.stringify(supplier),
      }),
    setSupplierActive: (id: number, active: boolean) =>
      request<{ success: boolean }>(
        `/suppliers/${id}/active?active=${active}`,
        { method: "PATCH" },
      ),
    deleteSupplier: (id: number) =>
      request<{ success: boolean }>(`/suppliers/${id}`, {
        method: "DELETE",
      }),
    listOrders: (params: {
      search: string;
      status: OrderStatus | "";
      fromDate: string;
      toDate: string;
      page: number;
      pageSize: number;
    }) => {
      const query = new URLSearchParams({
        search: params.search,
        page: String(params.page),
        page_size: String(params.pageSize),
      });
      if (params.status) query.set("status", params.status);
      if (params.fromDate) query.set("from_date", params.fromDate);
      if (params.toDate) query.set("to_date", params.toDate);
      return request<PurchaseOrderListResponse>(`?${query}`);
    },
    getOrder: (id: number) => request<PurchaseOrderResponse>(`/${id}`),
    createOrder: (document: PurchaseOrderDocument, status: OrderStatus) =>
      request<PurchaseOrderResponse>("", {
        method: "POST",
        body: JSON.stringify({ document, status }),
      }),
    updateOrder: (
      id: number,
      document: PurchaseOrderDocument,
      status: OrderStatus,
    ) =>
      request<PurchaseOrderResponse>(`/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ document, status }),
      }),
    deleteOrder: (id: number) =>
      request<void>(`/${id}`, { method: "DELETE" }),
    duplicateOrder: (id: number) =>
      request<PurchaseOrderResponse>(`/${id}/duplicate`, {
        method: "POST",
      }),
    preview: (document: PurchaseOrderDocument) =>
      requestBlob("/preview", {
        method: "POST",
        body: JSON.stringify(document),
      }),
    download: (id: number) => requestBlob(`/${id}/pdf`),
    asset: (id: number) => requestBlob(`/assets/${id}`),
    uploadAsset: (file: File, purpose: AssetPurpose) => {
      const form = new FormData();
      form.append("file", file);
      return request<AssetResponse>(`/assets?purpose=${purpose}`, {
        method: "POST",
        body: form,
      });
    },
  };
}
