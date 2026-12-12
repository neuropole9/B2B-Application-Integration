
/**
 * General Quotation API configuration.
 *
 * Uses the existing Project Management backend.
 * All General Quotation requests are isolated
 * under /api/general.
 */

/**
 * Convert original General Quotation API paths
 * into the integrated application's API paths.
 *
 * Example:
 * /api/quotation/pdf
 * becomes:
 * /api/general/quotation/pdf
 */
export function apiUrl(path: string): string {
  const normalizedPath = path.startsWith("/")
    ? path
    : `/${path}`;

  let generalPath: string;

  if (
    normalizedPath === "/api/general" ||
    normalizedPath.startsWith("/api/general/")
  ) {
    generalPath = normalizedPath;
  } else if (normalizedPath.startsWith("/api/")) {
    generalPath = normalizedPath.replace(
      /^\/api\//,
      "/api/general/"
    );
  } else {
    generalPath = `/api/general${normalizedPath}`;
  }

  return generalPath;
}


/**
 * Use the Clerk authentication session
 * already managed by Project Management.
 */
export type GeneralTokenGetter = () => Promise<
  string | null
>;

let tokenGetter: GeneralTokenGetter | null = null;


/**
 * Called by GeneralWorkspace when mounted.
 */
export function setGeneralTokenGetter(
  getter: GeneralTokenGetter | null
): void {
  tokenGetter = getter;
}


/**
 * Authenticated requests for PDF generation,
 * PDF imports and saved quotations.
 */
export async function generalFetch(
  input: RequestInfo | URL,
  options: RequestInit = {}
): Promise<Response> {
  if (!tokenGetter) {
    throw new Error(
      "General Quotation authentication is not initialized."
    );
  }

  const token = await tokenGetter();

  if (!token) {
    throw new Error(
      "Please sign in to access General Quotations."
    );
  }

  const headers = new Headers(options.headers);

  headers.set(
    "Authorization",
    `Bearer ${token}`
  );

  return fetch(input, {
    ...options,
    headers,
  });
}
