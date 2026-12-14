
import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { createPortal } from "react-dom";
import { useAuth } from "../../b2bSession";
import {
  ArrowLeft,
  ArrowRight,
  FilePlus2,
  FolderOpen,
} from "lucide-react";

import QuotationBuilder from "./pages/QuotationBuilder";
import type { TemplateId } from "./types/template";
import { setGeneralTokenGetter } from "./utils/apiBase";

import generalStyles from "./general.css?raw";
import quotationStyles from "./styles/QuoteDeskPages.css?raw";

type WorkspaceScreen = "home" | "new" | "saved";

interface GeneralWorkspaceProps {
  onBack: () => void;
  onBackHandlerChange?: (handler: (() => void) | null) => void;
  isAdmin?: boolean;
  startInSavedQuotations?: boolean;
}

const fullScreenStyles = `
  :host {
    display: block;
    width: 100%;
    min-width: 0;
    font-family: Inter, system-ui, sans-serif;
    background: #f4f6fa;
    color: #172033;
  }

  [data-general-quotation-root] {
    width: 100%;
    min-width: 0;
    min-height: 100%;
    box-sizing: border-box;
  }

  .topbar.builder-topbar {
    position: static !important;
    width: 100% !important;
    height: auto !important;
    min-height: 78px;
    padding: 16px 24px !important;
    display: flex !important;
    flex-wrap: wrap !important;
    align-items: center !important;
    gap: 14px 20px !important;
    box-sizing: border-box;
  }

  .builder-topbar .builder-actions {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 8px !important;
    align-items: center !important;
    justify-content: flex-end;
    max-width: 100%;
    min-width: 0;
  }

  .builder-topbar .builder-actions button {
    white-space: nowrap;
  }

  .builder-layout,
  .builder-form-panel,
  .qd-saved-view {
    min-width: 0;
  }

  @media (max-width: 768px) {
    .topbar.builder-topbar {
      padding: 14px !important;
      align-items: flex-start !important;
    }

    .builder-topbar .builder-actions {
      justify-content: flex-start;
      width: 100%;
    }
  }
`;

export default function GeneralWorkspace({
  onBack,
  onBackHandlerChange,
  isAdmin = false,
  startInSavedQuotations = false,
}: GeneralWorkspaceProps) {
  const {
    getToken,
    isLoaded,
    isSignedIn,
  } = useAuth();

  const [screen, setScreen] = useState<WorkspaceScreen>(
    () => startInSavedQuotations ? "saved" : "home"
  );

  const [selectedTemplate, setSelectedTemplate] =
    useState<TemplateId>("classic");

  const shadowHostRef = useRef<HTMLDivElement>(null);

  const [portalRoot, setPortalRoot] =
    useState<HTMLDivElement | null>(null);

  const fullScreen = screen !== "home";

  // Reuse authentication from the main application.
  useEffect(() => {
    if (!isLoaded || !isSignedIn) {
      setGeneralTokenGetter(null);
      return;
    }

    setGeneralTokenGetter(async () => {
      const token = await getToken();
      return token ?? null;
    });

    return () => {
      setGeneralTokenGetter(null);
    };
  }, [getToken, isLoaded, isSignedIn]);

  // Set up the original quotation styles inside Shadow DOM.
  // The host is rendered at document.body level, not inside
  // the dashboard content area.
  useEffect(() => {
    const host = shadowHostRef.current;
    if (!host) return;

    const shadow =
      host.shadowRoot ??
      host.attachShadow({ mode: "open" });

    let style = shadow.querySelector<HTMLStyleElement>(
      "style[data-general-workspace-styles]"
    );

    if (!style) {
      style = document.createElement("style");

      style.setAttribute(
        "data-general-workspace-styles",
        ""
      );

      style.textContent = [
        generalStyles,
        quotationStyles,
        fullScreenStyles,
      ].join("\n");

      shadow.appendChild(style);
    }

    let root = shadow.querySelector<HTMLDivElement>(
      "[data-general-quotation-root]"
    );

    if (!root) {
      root = document.createElement("div");

      root.setAttribute(
        "data-general-quotation-root",
        ""
      );

      shadow.appendChild(root);
    }

    setPortalRoot(root);
  }, []);

  // Prevent the underlying dashboard from scrolling when
  // the full-screen quotation workspace is open.
  useEffect(() => {
    if (!fullScreen) return;

    const previousOverflow =
      document.body.style.overflow;

    document.body.style.overflow = "hidden";

    return () => {
      document.body.style.overflow =
        previousOverflow;
    };
  }, [fullScreen]);

  function openNewQuotation() {
    setSelectedTemplate("classic");
    setScreen("new");
  }

  function openSavedQuotations() {
    setScreen("saved");
  }

  const returnHome = useCallback(() => {
    if (
      !window.confirm(
        "Return to General Quotation Home? Save any unsaved changes first."
      )
    ) {
      return;
    }

    setScreen("home");
  }, []);

  const handleGlobalBack = useCallback(() => {
    if (screen === "home") {
      onBack();
    } else {
      returnHome();
    }
  }, [onBack, returnHome, screen]);

  useEffect(() => {
    onBackHandlerChange?.(handleGlobalBack);
    return () => onBackHandlerChange?.(null);
  }, [handleGlobalBack, onBackHandlerChange]);

  return (
    <>
      {/* General Quotation home page */}
      {screen === "home" && (
        <section
          style={{
            width: "100%",
            maxWidth: 1200,
            margin: "0 auto",
            padding: "20px 4px 48px",
            fontFamily:
              "Inter, system-ui, sans-serif",
          }}
        >
          <button
            type="button"
            onClick={onBack}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 8,
              border: "none",
              background: "transparent",
              color: "#526581",
              fontWeight: 600,
              fontSize: 13,
              padding: "8px 0",
              cursor: "pointer",
              marginBottom: 28,
            }}
          >
            <ArrowLeft size={16} />
            All quotation categories
          </button>

          <header style={{ marginBottom: 36 }}>
            <div
              style={{
                fontSize: 11,
                fontWeight: 800,
                color: "#2563eb",
                letterSpacing: "0.13em",
                marginBottom: 12,
              }}
            >
              ALPHANUMERIC / QUOTATIONS
            </div>

            <h1
              style={{
                fontSize: "clamp(28px, 3vw, 38px)",
                fontWeight: 800,
                color: "#13233e",
                margin: "0 0 12px",
                letterSpacing: "-0.035em",
              }}
            >
              General Quotation
            </h1>

            <p
              style={{
                fontSize: 15,
                lineHeight: 1.7,
                color: "#64748b",
                margin: 0,
              }}
            >
              Create new quotations and manage
              your existing quotation records.
            </p>
          </header>

          <div
            style={{
              display: "grid",
              gridTemplateColumns:
                "repeat(auto-fit, minmax(260px, 1fr))",
              gap: 22,
            }}
          >
            <button
              type="button"
              onClick={openNewQuotation}
              disabled={!isLoaded || !isSignedIn}
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "flex-start",
                textAlign: "left",
                minHeight: 260,
                padding: 30,
                border: "1px solid #dbe5f3",
                borderRadius: 16,
                background: "#fff",
                boxShadow:
                  "0 6px 24px rgba(15,23,42,0.04)",
                cursor: "pointer",
              }}
            >
              <span
                style={{
                  display: "flex",
                  justifyContent: "center",
                  alignItems: "center",
                  width: 56,
                  height: 56,
                  borderRadius: 14,
                  background: "#eaf2ff",
                  color: "#2563eb",
                  marginBottom: 26,
                }}
              >
                <FilePlus2 size={26} />
              </span>

              <strong
                style={{
                  fontSize: 22,
                  color: "#142643",
                  marginBottom: 10,
                }}
              >
                New Quotation
              </strong>

              <span
                style={{
                  fontSize: 14,
                  color: "#64748b",
                  lineHeight: 1.7,
                  marginBottom: 25,
                }}
              >
                Create a new quotation with client
                details, product BOQ, terms and
                conditions.
              </span>

              <span
                style={{
                  marginTop: "auto",
                  display: "flex",
                  alignItems: "center",
                  gap: 8,
                  color: "#2563eb",
                  fontSize: 14,
                  fontWeight: 700,
                }}
              >
                Create quotation
                <ArrowRight size={17} />
              </span>
            </button>

            <button
              type="button"
              onClick={openSavedQuotations}
              disabled={!isLoaded || !isSignedIn}
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "flex-start",
                textAlign: "left",
                minHeight: 260,
                padding: 30,
                border: "1px solid #dbe5f3",
                borderRadius: 16,
                background: "#fff",
                boxShadow:
                  "0 6px 24px rgba(15,23,42,0.04)",
                cursor: "pointer",
              }}
            >
              <span
                style={{
                  display: "flex",
                  justifyContent: "center",
                  alignItems: "center",
                  width: 56,
                  height: 56,
                  borderRadius: 14,
                  background: "#e8f8f3",
                  color: "#059669",
                  marginBottom: 26,
                }}
              >
                <FolderOpen size={26} />
              </span>

              <strong
                style={{
                  fontSize: 22,
                  color: "#142643",
                  marginBottom: 10,
                }}
              >
                Saved Quotations
              </strong>

              <span
                style={{
                  fontSize: 14,
                  color: "#64748b",
                  lineHeight: 1.7,
                  marginBottom: 25,
                }}
              >
                View, search, edit, preview,
                download PDF and delete previously
                saved quotations.
              </span>

              <span
                style={{
                  marginTop: "auto",
                  display: "flex",
                  alignItems: "center",
                  gap: 8,
                  color: "#059669",
                  fontSize: 14,
                  fontWeight: 700,
                }}
              >
                View saved quotations
                <ArrowRight size={17} />
              </span>
            </button>
          </div>
        </section>
      )}

      {/* Full-viewport workspace outside the dashboard */}
      {createPortal(
        <div
          role="dialog"
          aria-label="General Quotation Workspace"
          aria-modal="true"
          style={{
            display: fullScreen ? "flex" : "none",
            flexDirection: "column",
            position: "fixed",
            inset: 0,
            width: "100%",
            height: "100dvh",
            zIndex: 2147483000,
            background: "#f4f6fa",
            overflow: "hidden",
            fontFamily:
              "Inter, system-ui, sans-serif",
          }}
        >
          {/* Full-screen navigation header */}
          <header
            style={{
              flex: "0 0 auto",
              minHeight: 66,
              padding: "12px 24px",
              background: "#fff",
              borderBottom:
                "1px solid #e2e8f0",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: 12,
              boxSizing: "border-box",
            }}
          >
            <button
              type="button"
              onClick={returnHome}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 10,
                color: "#2563eb",
                background: "transparent",
                border: "none",
                cursor: "pointer",
                fontSize: 14,
                fontWeight: 700,
                padding: "8px 0",
              }}
            >
              <ArrowLeft size={18} />
              General Quotation Home
            </button>

            <strong
              style={{
                color: "#334155",
                fontSize: 14,
              }}
            >
              {screen === "saved"
                ? "Saved Quotations"
                : "New Quotation"}
            </strong>
          </header>

          {/* Scrollable full-width quotation application */}
          <div
            style={{
              width: "100%",
              flex: "1 1 auto",
              minHeight: 0,
              minWidth: 0,
              overflowX: "hidden",
              overflowY: "auto",
            }}
          >
            <div
              ref={shadowHostRef}
              style={{
                display: "block",
                width: "100%",
                minWidth: 0,
                minHeight: "100%",
              }}
            />

            {portalRoot &&
              fullScreen &&
              createPortal(
                <QuotationBuilder
                  key={screen}
                  selectedTemplate={selectedTemplate}
                  onTemplateChange={
                    setSelectedTemplate
                  }
                  onBack={returnHome}
                  isAdmin={isAdmin}
                  hideSavedQuotationsButton={false}
                  startInSavedQuotations={
                    screen === "saved"
                  }
                />,
                portalRoot
              )}
          </div>
        </div>,
        document.body
      )}
    </>
  );
}
