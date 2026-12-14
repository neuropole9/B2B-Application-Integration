import { useCallback, useEffect, useState } from "react";
import { B2B_URL, getToken, logout, SessionError } from "./b2bSession";
import Dashboard from "./dashboard/Dashboard";
import EmployeeDashboard from "./dashboard/EmployeeDashboard";
import PurchaseOrderModule from "./features/purchase_order/PurchaseOrderModule";

type User = {
  id: number;
  clerk_user_id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
};
type MeResponse = { authenticated: boolean; user: User };
const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [pathname, setPathname] = useState(() => window.location.pathname);
  const refresh = useCallback(() => setAttempt((n) => n + 1), []);

  useEffect(() => {
    const onPopState = () => setPathname(window.location.pathname);
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    let permanentlyDenied = false;
    let checking = false;
    setLoading(true);
    setError("");
    setUser(null);
    async function verify() {
      if (permanentlyDenied || checking) return;
      checking = true;
      try {
        const token = await getToken();
        const response = await fetch(`${API_URL}/api/auth/me`, {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });
        if (response.status === 401) throw new SessionError(401);
        if (response.status === 403) throw new SessionError(403);
        if (!response.ok) throw new Error(`Backend error (${response.status}).`);
        const result: MeResponse = await response.json();
        if (!result.authenticated || !result.user?.is_active) throw new Error("Access denied.");
        if (active) {
          setError("");
          setUser(result.user);
        }
      } catch (err) {
        if (err instanceof SessionError && err.status === 403) permanentlyDenied = true;
        if (active && err instanceof SessionError && err.status === 401 && window.top === window) {
          window.location.replace(B2B_URL + "/login");
        }
        if (active) {
          setUser(null);
          setError(err instanceof Error ? err.message : "Cannot reach backend.");
        }
      } finally {
        checking = false;
        if (active) setLoading(false);
      }
    }
    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") void verify();
    };
    void verify();
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      active = false;
      controller.abort();
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [attempt]);

  if (loading) return <main className="center"><p>Verifying account…</p></main>;
  if (error) return <main className="center"><div className="message"><h2>Unable to access application</h2><p>{error}</p><div className="actions"><button onClick={refresh}>Retry</button><button className="secondary" onClick={() => void logout()}>Sign out</button></div></div></main>;
  if (!user) return <main className="center">No user profile returned.</main>;
  if (pathname === "/purchase-orders") {
    return (
      <PurchaseOrderModule
        user={user}
        onBackToHome={() => {
          window.history.pushState(null, "", "/");
          setPathname("/");
        }}
      />
    );
  }
  if (user.role === "admin" || user.role === "super_admin") return <Dashboard user={user} />;
  return <EmployeeDashboard user={user} />;
}
