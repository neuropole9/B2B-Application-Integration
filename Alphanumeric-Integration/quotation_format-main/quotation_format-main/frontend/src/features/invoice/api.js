import axios from "axios";

const api = axios.create({ baseURL: "/api/invoice" });

let dashboardStatsRequest;

export function getDashboardStats() {
  if (!dashboardStatsRequest) {
    dashboardStatsRequest = api
      .get("/dashboard/stats")
      .finally(() => {
        dashboardStatsRequest = undefined;
      });
  }
  return dashboardStatsRequest;
}

export function parseDashboardStats(data) {
  const isInvoiceSummary = (invoice) =>
    invoice !== null &&
    typeof invoice === "object" &&
    Number.isInteger(invoice.id) &&
    typeof invoice.invoice_number === "string" &&
    typeof invoice.customer_name === "string" &&
    typeof invoice.invoice_date === "string" &&
    typeof invoice.payment_status === "string" &&
    typeof invoice.grand_total === "number" &&
    Number.isFinite(invoice.grand_total);

  if (
    data === null ||
    typeof data !== "object" ||
    !Number.isInteger(data.total_invoices) ||
    typeof data.total_value !== "number" ||
    !Number.isFinite(data.total_value) ||
    !Number.isInteger(data.paid_invoices) ||
    !Number.isInteger(data.unpaid_invoices) ||
    !Array.isArray(data.recent_invoices) ||
    !data.recent_invoices.every(isInvoiceSummary)
  ) {
    throw new Error("Invoice dashboard returned an unexpected response.");
  }

  return data;
}

export function getApiError(error, fallback) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => item?.msg).filter(Boolean);
    if (messages.length) return messages.join("; ");
  }
  if (error?.response?.status >= 500) return fallback;
  if (error?.message) return error.message;
  return fallback;
}

export default api;
