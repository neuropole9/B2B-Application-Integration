import { useEffect, useState } from "react";
import { useAuth } from "@clerk/react";
import { BrowserRouter, NavLink, Route, Routes, useNavigate } from "react-router-dom";
import { ArrowLeft, FilePlus2, Files, LayoutDashboard, Plus } from "lucide-react";
import type { InternalAxiosRequestConfig } from "axios";
import api from "./api";
import Dashboard from "./pages/Dashboard";
import InvoiceForm from "./pages/InvoiceForm";
import Products from "./pages/Products";
import SavedInvoices from "./pages/SavedInvoices";
import "./invoice.css";

type BackHandlerChange = (handler: (() => void) | null) => void;

function InvoiceShell({ onBack }: { onBack: () => void }) {
  const navigate = useNavigate();

  return (
    <div className="invoice-app-shell">
      <aside className="invoice-sidebar">
        <div className="invoice-brand"><span className="invoice-brand-mark">AI</span><span>InvoicePro</span></div>
        <nav>
          <NavLink to="/" end className={({ isActive }) => isActive ? "invoice-nav-link active" : "invoice-nav-link"}><LayoutDashboard size={18}/>Dashboard</NavLink>
          <NavLink to="/create" className={({ isActive }) => isActive ? "invoice-nav-link active" : "invoice-nav-link"}><FilePlus2 size={18}/>Create Invoice</NavLink>
          <NavLink to="/invoices" className={({ isActive }) => isActive ? "invoice-nav-link active" : "invoice-nav-link"}><Files size={18}/>Saved Invoices</NavLink>
        </nav>
        <button type="button" className="invoice-back" onClick={onBack}><ArrowLeft size={16}/>Back to Quotations</button>
      </aside>
      <main className="invoice-main">
        <header className="invoice-topbar">
          <span>Automatic Invoice Generator</span>
          <button type="button" className="button primary" onClick={() => navigate("/create")}><Plus size={16}/>Create Invoice</button>
        </header>
        <div className="invoice-content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/create" element={<InvoiceForm />} />
            <Route path="/edit/:id" element={<InvoiceForm />} />
            <Route path="/products" element={<Products />} />
            <Route path="/invoices" element={<SavedInvoices />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}

export default function InvoiceWorkspace({
  onBack,
  onBackHandlerChange,
}: {
  onBack: () => void;
  onBackHandlerChange?: BackHandlerChange;
}) {
  const { isLoaded, isSignedIn, getToken } = useAuth();
  const [authReady, setAuthReady] = useState(false);
  const [authError, setAuthError] = useState("");
  const [authRetry, setAuthRetry] = useState(0);

  useEffect(() => {
    let active = true;
    let interceptor: number | undefined;
    setAuthReady(false);
    setAuthError("");

    if (isLoaded && isSignedIn) {
      interceptor = api.interceptors.request.use(
        async (config: InternalAxiosRequestConfig) => {
          const token = await getToken();
          if (!token) {
            throw new Error("Clerk session token unavailable. Sign in again.");
          }
          config.headers.set("Authorization", `Bearer ${token}`);
          return config;
        },
      );

      void getToken()
        .then((token) => {
          if (!token) {
            throw new Error("Clerk session token unavailable.");
          }
          if (active) setAuthReady(true);
        })
        .catch(() => {
          if (active) {
            setAuthError("Could not initialize the Invoice session. Retry or sign in again.");
          }
        });
    } else if (isLoaded) {
      setAuthError("An active Clerk session is required to open Invoice.");
    }

    return () => {
      active = false;
      if (interceptor !== undefined) {
        api.interceptors.request.eject(interceptor);
      }
    };
  }, [getToken, isLoaded, isSignedIn, authRetry]);

  useEffect(() => {
    const handleGlobalBack = () => {
      const path = window.location.pathname.replace(/\/+$/, "");
      const target = /^\/quotations\/invoice\/(?:edit\/[^/]+|invoices\/[^/]+)$/.test(
        path,
      )
        ? "/quotations/invoice/invoices"
        : "/quotations/invoice";

      window.history.pushState(null, "", target);
      window.dispatchEvent(new PopStateEvent("popstate"));
    };

    onBackHandlerChange?.(handleGlobalBack);
    return () => onBackHandlerChange?.(null);
  }, [onBackHandlerChange]);

  if (!isLoaded || (isSignedIn && !authReady && !authError)) {
    return <div className="invoice-content"><div className="loading">Checking your Invoice session...</div></div>;
  }

  if (authError) {
    return (
      <div className="invoice-content">
        <div className="error-state" role="alert">
          {authError}
          <div className="actions">
            <button type="button" className="button primary" onClick={() => setAuthRetry((value) => value + 1)}>Retry</button>
            <button type="button" className="button" onClick={onBack}>Back to Quotations</button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <BrowserRouter basename="/quotations/invoice">
      <InvoiceShell onBack={onBack} />
    </BrowserRouter>
  );
}
