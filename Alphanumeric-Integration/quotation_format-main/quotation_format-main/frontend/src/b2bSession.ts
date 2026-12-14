export const B2B_URL = (import.meta.env.VITE_B2B_URL || "http://localhost:8080").replace(/\/$/, "");

export class SessionError extends Error {
  constructor(readonly status: number) {
    super(status === 401 ? "Sign in to B2B to continue." :
      status === 403 ? "Your B2B account does not have access to this Quotation workspace." :
      "Could not verify the B2B session.");
  }
}

function sessionRequest(operation: string) {
  const csrf = document.cookie.split("; ").find((cookie) => cookie.startsWith("csrf_token="));
  return fetch(B2B_URL + "/api/v1/auth/" + operation, {
    method: "POST",
    credentials: "include",
    headers: csrf ? { "X-CSRF-Token": decodeURIComponent(csrf.slice("csrf_token=".length)) } : {},
  });
}

let pending: Promise<string> | undefined;

async function requestToken(): Promise<string> {
  if (!document.cookie.split("; ").some((cookie) => cookie.startsWith("csrf_token="))) {
    throw new SessionError(401);
  }
  let response = await sessionRequest("quotation-token");
  if (response.status === 401) {
    const refreshed = await sessionRequest("refresh");
    if (!refreshed.ok && ![401, 403].includes(refreshed.status)) {
      throw new SessionError(refreshed.status);
    }
    response = await sessionRequest("quotation-token");
  }
  if (!response.ok) throw new SessionError(response.status);
  return (await response.json()).token;
}

export function getToken() {
  pending ??= requestToken().finally(() => { pending = undefined; });
  return pending;
}

export function useAuth() {
  // Workspaces mount only after App verifies the linked account.
  return { isLoaded: true, isSignedIn: true, getToken };
}

export async function logout() {
  const response = await sessionRequest("logout");
  if (response.ok || !document.cookie.includes("csrf_token=")) window.top?.location.assign(B2B_URL + "/login");
}
