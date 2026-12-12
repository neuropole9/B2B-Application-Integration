export type GlobalBackAction =
  | { type: "return-to-b2b" }
  | { type: "navigate"; path: string }
  | {
      type: "automation";
      view: "select-category" | "overview";
    }
  | {
      type: "module";
      module: "general" | "lighting" | "invoice";
      fallback: string;
    };

export function resolveGlobalBackAction(
  pathname: string,
): GlobalBackAction {
  const path = pathname.replace(/\/+$/, "") || "/";

  if (
    path === "/" ||
    path === "/quotations" ||
    path === "/quotations/new"
  ) {
    return { type: "return-to-b2b" };
  }

  if (path === "/quotations/automation") {
    return { type: "automation", view: "select-category" };
  }

  if (path === "/quotations/new/automation") {
    return { type: "automation", view: "overview" };
  }

  if (path === "/quotations/general" || path.startsWith("/quotations/general/")) {
    return {
      type: "module",
      module: "general",
      fallback: "/quotations",
    };
  }

  if (path === "/quotations/lighting" || path.startsWith("/quotations/lighting/")) {
    return {
      type: "module",
      module: "lighting",
      fallback:
        path === "/quotations/lighting"
          ? "/quotations"
          : "/quotations/lighting",
    };
  }

  if (path === "/quotations/invoice") {
    return { type: "navigate", path: "/quotations" };
  }

  if (path.startsWith("/quotations/invoice/")) {
    return {
      type: "module",
      module: "invoice",
      fallback: /^\/quotations\/invoice\/edit\/[^/]+$/.test(path) ||
        /^\/quotations\/invoice\/invoices\/[^/]+$/.test(path)
        ? "/quotations/invoice/invoices"
        : "/quotations/invoice",
    };
  }

  if (/^\/quotations\/[^/]+\/edit$/.test(path)) {
    return {
      type: "automation",
      view: "overview",
    };
  }

  const quotationDetail = path.match(/^\/quotations\/([^/]+)$/);
  if (quotationDetail) {
    return { type: "automation", view: "overview" };
  }

  const projectRoute = path.match(
    /^\/projects\/(\d+)(?:\/(tasks|quotations))?$/,
  );
  if (projectRoute) {
    return {
      type: "navigate",
      path: projectRoute[2]
        ? `/projects/${projectRoute[1]}`
        : "/projects",
    };
  }

  if (path === "/projects") {
    return { type: "navigate", path: "/" };
  }

  if (
    path === "/employees" ||
    path === "/pingo-screens" ||
    path === "/purchase-orders"
  ) {
    return { type: "navigate", path: "/quotations" };
  }

  return { type: "navigate", path: "/quotations" };
}
