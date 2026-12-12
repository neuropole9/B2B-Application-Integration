import { useCallback, useEffect, useState } from "react";
import { SignIn, SignOutButton, useAuth } from "@clerk/react";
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
  const { isLoaded, isSignedIn, userId, getToken } = useAuth();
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
    if (!isLoaded) return;
    if (!isSignedIn || !userId) {
      setUser(null);
      setError("");
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    let active = true;
    setLoading(true);
    setError("");
    setUser(null);
    (async () => {
      try {
        const token = await getToken();
        if (!token) throw new Error("Clerk session token unavailable.");
        const response = await fetch(`${API_URL}/api/auth/me`, {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        });
        if (response.status === 401) throw new Error("Backend rejected Clerk session (401). Check Clerk keys and JWT configuration.");
        if (response.status === 403) throw new Error("Your Clerk account does not have an active Quotation application account (403).");
        if (!response.ok) throw new Error(`Backend error (${response.status}).`);
        const result: MeResponse = await response.json();
        if (!result.authenticated || !result.user?.is_active) throw new Error("Access denied.");
        if (active) setUser(result.user);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Cannot reach backend.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; controller.abort(); };
  }, [getToken, isLoaded, isSignedIn, userId, attempt]);

  if (!isLoaded || (isSignedIn && loading)) return <main className="center"><p>Verifying account…</p></main>;
  if (!isSignedIn) return <main className="login"><div className="login-heading"><h1>AlphaNumeric</h1><p>Project Management · Authorized employee login</p></div><SignIn withSignUp={false} transferable={false} /></main>;
  if (error) return <main className="center"><div className="message"><h2>Unable to access application</h2><p>{error}</p><div className="actions"><button onClick={refresh}>Retry</button><SignOutButton><button className="secondary">Sign out</button></SignOutButton></div></div></main>;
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
