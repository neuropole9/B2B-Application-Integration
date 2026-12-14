import { pdf } from "@react-pdf/renderer";
import { Archive, ArrowLeft, Copy, Download, FileText, LogOut, Plus, RotateCcw, Save, Search, ShieldCheck, Trash2 } from "lucide-react";
import { nanoid } from "nanoid";
import { useEffect, useMemo, useState } from "react";
import { calculateTotals, currencyFormatter, validateForIssue, validateRows } from "./domain/calculations";
import { defaultColumns, makeQuotation, makeRow } from "./domain/defaults";
import { DEFAULT_SIGNATURE_SELECTION } from "./domain/types";
import type { AppState, Customer, EditableSection, ProductImage, Quotation, QuoteColumn } from "./domain/types";
import { loadState, resetState, saveState } from "./data/storage";
import { QuotationPdf } from "./pdf/QuotationPdf";
import { DigitalSignatureSection } from "./components/DigitalSignatureSection";
import { SpecificationTableEditor } from "./components/SpecificationTableEditor";
import { makeSpecGroup } from "./domain/specifications";

const MAIN_APP_ORIGINS = new Set([
  "http://127.0.0.1:5174",
  "http://localhost:5174"
]);
const BACK_TO_HOME_MESSAGE = "alphanumeric:pingo:back-to-home";
const AUTH_REQUEST_MESSAGE = "alphanumeric:pingo:auth-request";
const AUTH_TOKEN_MESSAGE = "alphanumeric:pingo:auth-token";
const AUTH_ERROR_MESSAGE = "alphanumeric:pingo:auth-error";

const now = () => new Date().toISOString();
const editorPanels = [
  { id: "company", label: "Company Settings" },
  { id: "customers", label: "Customers" },
  { id: "metadata", label: "Quotation Metadata" },
  { id: "equipment", label: "Equipment Information" },
  { id: "abstract", label: "Quotation Abstract" },
  { id: "sections", label: "Sections, Technical Details And Images" },
  { id: "validation", label: "Validation And Issue" }
];

function imageSourceToDataUrl(sourceUrl: string, label: string, revokeSource = false): Promise<string> {
  return new Promise((resolve, reject) => {
    const image = new window.Image();
    image.onload = () => {
      const maxDimension = 1400;
      const scale = Math.min(1, maxDimension / Math.max(image.naturalWidth, image.naturalHeight));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
      const context = canvas.getContext("2d");
      if (!context) {
        if (revokeSource) URL.revokeObjectURL(sourceUrl);
        reject(new Error(`Could not process ${label}.`));
        return;
      }
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      if (revokeSource) URL.revokeObjectURL(sourceUrl);
      resolve(canvas.toDataURL("image/jpeg", 0.82));
    };
    image.onerror = () => {
      if (revokeSource) URL.revokeObjectURL(sourceUrl);
      reject(new Error(`Could not read ${label}.`));
    };
    image.src = sourceUrl;
  });
}

async function fileToSignatureDataUrl(file: File): Promise<string> {
  if (!["image/png", "image/jpeg"].includes(file.type)) {
    throw new Error(`${file.name} is not a supported image.`);
  }
  if (file.size > 2_000_000) {
    throw new Error(`${file.name} must be 2 MB or smaller.`);
  }
  const header = new Uint8Array(await file.slice(0, 8).arrayBuffer());
  const isPng = file.type === "image/png"
    && [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a].every((value, index) => header[index] === value);
  const isJpeg = file.type === "image/jpeg" && header[0] === 0xff && header[1] === 0xd8 && header[2] === 0xff;
  if (!isPng && !isJpeg) throw new Error(`${file.name} is not a valid PNG or JPEG image.`);

  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error(`Could not read ${file.name}.`));
    reader.onload = () => {
      const dataUrl = reader.result;
      if (typeof dataUrl !== "string") {
        reject(new Error(`Could not read ${file.name}.`));
        return;
      }
      const image = new window.Image();
      image.onerror = () => reject(new Error(`${file.name} is not a valid image.`));
      image.onload = () => {
        if (image.naturalWidth * image.naturalHeight > 25_000_000) {
          reject(new Error(`${file.name} exceeds the 25 megapixel limit.`));
          return;
        }
        resolve(dataUrl);
      };
      image.src = dataUrl;
    };
    reader.readAsDataURL(file);
  });
}

function fileToDataUrl(file: File): Promise<string> {
  if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
    return Promise.reject(new Error(`${file.name} is not a supported image.`));
  }
  if (file.size > 8_000_000) {
    return Promise.reject(new Error(`${file.name} must be 8 MB or smaller.`));
  }
  return imageSourceToDataUrl(URL.createObjectURL(file), file.name, true);
}

function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Could not read the default signature image."));
    reader.onload = () => {
      if (typeof reader.result === "string") resolve(reader.result);
      else reject(new Error("Could not read the default signature image."));
    };
    reader.readAsDataURL(blob);
  });
}

async function uploadSignature(file: File, token: string): Promise<string> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch("/api/pingo-screens/signature", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form
  });
  if (!response.ok) {
    let detail = `Signature upload failed (${response.status}).`;
    try {
      const body = await response.json() as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // Retain the HTTP status when the server does not return JSON.
    }
    throw new Error(detail);
  }
  const body = await response.json() as { signature_id?: unknown };
  if (typeof body.signature_id !== "string" || !/^custom:[0-9a-f]{32}\.(png|jpeg)$/.test(body.signature_id)) {
    throw new Error("The signature upload returned an invalid reference.");
  }
  return body.signature_id;
}

function nextQuoteNumber(state: AppState) {
  return `${state.company.quotePrefix}/${new Date().getFullYear()}-${String(state.company.nextQuoteNumber).padStart(4, "0")}`;
}

export function App() {
  const [state, setState] = useState<AppState>(() => loadState());
  const [selectedId, setSelectedId] = useState(state.quotations[0]?.id ?? "");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const [relatedOpen, setRelatedOpen] = useState(false);
  const [activeSectionId, setActiveSectionId] = useState("");
  const [saveMessage, setSaveMessage] = useState("Saved locally");
  const [pdfUrl, setPdfUrl] = useState("");
  const [authToken, setAuthToken] = useState("");
  const [defaultSignatureDataUrl, setDefaultSignatureDataUrl] = useState("");
  const [defaultSignatureLoading, setDefaultSignatureLoading] = useState(true);
  const [defaultSignatureError, setDefaultSignatureError] = useState("");
  const [signatureUploadError, setSignatureUploadError] = useState("");
  const [signatureAssetError, setSignatureAssetError] = useState("");
  const [customSignatureDataUrls, setCustomSignatureDataUrls] = useState<Record<string, string>>({});
  const [customSignatureLoading, setCustomSignatureLoading] = useState(false);
  const [signatureUploading, setSignatureUploading] = useState(false);
  const [signatureUploadPreview, setSignatureUploadPreview] = useState<{ quotationId: string; dataUrl: string } | null>(null);
  const selected = state.quotations.find((quotation) => quotation.id === selectedId) ?? state.quotations[0];
  const selectedSignatureReference = selected?.signatureDataUrl?.startsWith("custom:")
    ? selected.signatureDataUrl
    : "";
  const selectedCustomSignatureDataUrl = selectedSignatureReference
    ? customSignatureDataUrls[selectedSignatureReference]
    : undefined;
  const activeSignatureDataUrl = selected?.signatureDataUrl === DEFAULT_SIGNATURE_SELECTION
    ? defaultSignatureDataUrl
    : selectedSignatureReference
      ? selectedCustomSignatureDataUrl
      : selected?.signatureDataUrl;
  const uploadPreviewDataUrl = signatureUploadPreview?.quotationId === selected?.id
    ? signatureUploadPreview.dataUrl
    : undefined;
  const customer = state.customers.find((item) => item.id === selected?.customerId);
  const totals = selected ? calculateTotals(selected) : null;
  const formatter = currencyFormatter(selected?.currency ?? state.company.currency);
  const validationErrors = selected ? validateForIssue(selected) : [];
  const hiddenPanels = state.ui.hiddenEditorPanels;
  const isPanelHidden = (panelId: string) => hiddenPanels.includes(panelId);

  useEffect(() => {
    if (window.parent === window) {
      const studio = new URL(window.location.href);
      studio.port = "5174";
      studio.pathname = "/pingo-screens";
      studio.search = "";
      studio.hash = "";
      window.location.replace(studio);
      return;
    }

    function handleAuthMessage(event: MessageEvent<unknown>) {
      if (!MAIN_APP_ORIGINS.has(event.origin) || event.source !== window.parent) return;
      if (typeof event.data !== "object" || event.data === null || !("type" in event.data)) return;
      const message = event.data as { type?: unknown; token?: unknown; detail?: unknown };
      if (message.type === AUTH_TOKEN_MESSAGE && typeof message.token === "string") {
        setAuthToken(message.token);
        setDefaultSignatureError("");
      } else if (message.type === AUTH_ERROR_MESSAGE && typeof message.detail === "string") {
        setDefaultSignatureLoading(false);
        setDefaultSignatureError(message.detail);
      }
    }

    window.addEventListener("message", handleAuthMessage);
    for (const origin of MAIN_APP_ORIGINS) {
      window.parent.postMessage({ type: AUTH_REQUEST_MESSAGE }, origin);
    }
    return () => window.removeEventListener("message", handleAuthMessage);
  }, []);

  useEffect(() => {
    if (!authToken) return;
    let cancelled = false;
    setDefaultSignatureLoading(true);
    setDefaultSignatureError("");
    fetch("/api/pingo-screens/signature/default", {
      headers: { Authorization: `Bearer ${authToken}` }
    }).then(async (response) => {
      if (!response.ok) {
        throw new Error(`Default signature request failed (${response.status}).`);
      }
      if (!response.headers.get("content-type")?.toLowerCase().startsWith("image/png")) {
        throw new Error("The default signature endpoint returned an invalid image type.");
      }
      return blobToDataUrl(await response.blob());
    }).then((dataUrl) => {
      if (!cancelled) setDefaultSignatureDataUrl(dataUrl);
    }).catch((error: unknown) => {
      if (!cancelled) {
        setDefaultSignatureError(error instanceof Error ? error.message : "Could not load the protected default signature.");
      }
    }).finally(() => {
      if (!cancelled) setDefaultSignatureLoading(false);
    });
    return () => { cancelled = true; };
  }, [authToken]);

  useEffect(() => {
    if (!selectedSignatureReference || !authToken || customSignatureDataUrls[selectedSignatureReference]) {
      setCustomSignatureLoading(false);
      return;
    }
    let cancelled = false;
    setCustomSignatureLoading(true);
    setSignatureAssetError("");
    fetch(`/api/pingo-screens/signature/${encodeURIComponent(selectedSignatureReference)}`, {
      headers: { Authorization: `Bearer ${authToken}` }
    }).then(async (response) => {
      if (!response.ok) throw new Error(`Saved signature request failed (${response.status}).`);
      const contentType = response.headers.get("content-type")?.toLowerCase();
      if (contentType !== "image/png" && contentType !== "image/jpeg") {
        throw new Error("The saved signature endpoint returned an invalid image type.");
      }
      return blobToDataUrl(await response.blob());
    }).then((dataUrl) => {
      if (!cancelled) {
        setCustomSignatureDataUrls((current) => ({ ...current, [selectedSignatureReference]: dataUrl }));
      }
    }).catch((error: unknown) => {
      if (!cancelled) {
        setSignatureAssetError(error instanceof Error ? error.message : "Could not load the saved signature.");
      }
    }).finally(() => {
      if (!cancelled) setCustomSignatureLoading(false);
    });
    return () => { cancelled = true; };
  }, [selectedSignatureReference, authToken, customSignatureDataUrls]);

  useEffect(() => {
    if (!selected?.productImages.some((image) => image.dataUrl.startsWith("data:image/webp"))) return;
    let cancelled = false;
    Promise.all(selected.productImages.map(async (image) => (
      image.dataUrl.startsWith("data:image/webp")
        ? { ...image, dataUrl: await imageSourceToDataUrl(image.dataUrl, image.caption) }
        : image
    ))).then((images) => {
      if (cancelled) return;
      setState((current) => ({
        ...current,
        quotations: current.quotations.map((quotation) => (
          quotation.id === selected.id ? { ...quotation, productImages: images, updatedAt: now() } : quotation
        ))
      }));
    }).catch(() => setSaveMessage("Please re-upload the product images."));
    return () => { cancelled = true; };
  }, [selected]);

  useEffect(() => {
    try {
      saveState(state);
      setSaveMessage(`Autosaved ${new Date().toLocaleTimeString("en-IN", { timeZone: state.company.timezone })}`);
    } catch {
      setSaveMessage("Local storage is full. Remove some uploaded images before leaving this page.");
    }
  }, [state]);

  useEffect(() => {
    if (!selected) return;
    if (!selected.sections.some((section) => section.id === activeSectionId)) {
      const firstSection = [...selected.sections].sort((a, b) => a.order - b.order)[0];
      setActiveSectionId(firstSection?.id ?? "");
    }
  }, [activeSectionId, selected]);

  useEffect(() => {
    let cancelled = false;
    // Coalesce rapid typing and ignore out-of-date asynchronous PDF renders.
    const timer = window.setTimeout(async () => {
      if (!selected) return;
      const signatureUnavailable = (
        selected.signatureDataUrl === DEFAULT_SIGNATURE_SELECTION && !defaultSignatureDataUrl
      ) || (
        Boolean(selectedSignatureReference) && !selectedCustomSignatureDataUrl
      );
      if (signatureUnavailable) {
        setPdfUrl("");
        return;
      }
      try {
        const blob = await pdf(
          <QuotationPdf
            quotation={selected}
            customer={customer}
            company={state.company}
            hiddenPanels={hiddenPanels}
            signatureImageDataUrl={activeSignatureDataUrl}
          />
        ).toBlob();
        if (!cancelled) setPdfUrl(URL.createObjectURL(blob));
      } catch {
        if (!cancelled) setPdfUrl("");
      }
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [
    selected,
    customer,
    state.company,
    hiddenPanels,
    defaultSignatureDataUrl,
    selectedSignatureReference,
    selectedCustomSignatureDataUrl,
    activeSignatureDataUrl
  ]);

  // Revoke only after a PDF preview has actually been replaced or unmounted.
  useEffect(() => () => { if (pdfUrl) URL.revokeObjectURL(pdfUrl); }, [pdfUrl]);

  const filtered = useMemo(() => {
    return state.quotations.filter((quotation) => {
      const linkedCustomer = state.customers.find((item) => item.id === quotation.customerId);
      const text = `${quotation.quoteNumber} ${linkedCustomer?.companyName ?? ""} ${quotation.projectName} ${quotation.projectType}`.toLowerCase();
      return text.includes(query.toLowerCase()) && (status === "all" || quotation.status === status);
    });
  }, [state.quotations, state.customers, query, status]);

  const updateQuote = (patch: Partial<Quotation>) => {
    if (!selected) return;
    setState((current) => ({
      ...current,
      quotations: current.quotations.map((quotation) =>
        quotation.id === selected.id ? { ...quotation, ...patch, version: quotation.version + 1, updatedAt: now() } : quotation
      )
    }));
  };

  const handleSignatureUpload = async (file: File) => {
    if (!selected) return;
    setSignatureUploadError("");
    setSignatureUploading(true);
    try {
      const previewDataUrl = await fileToSignatureDataUrl(file);
      setSignatureUploadPreview({ quotationId: selected.id, dataUrl: previewDataUrl });
      if (!authToken) throw new Error("An active B2B sign-in is required to upload a signature.");
      const signatureReference = await uploadSignature(file, authToken);
      setCustomSignatureDataUrls((current) => ({ ...current, [signatureReference]: previewDataUrl }));
      setSignatureAssetError("");
      updateQuote({ signatureDataUrl: signatureReference });
    } catch (error) {
      setSignatureUploadError(error instanceof Error ? error.message : "Could not add the signature image.");
    } finally {
      setSignatureUploadPreview(null);
      setSignatureUploading(false);
    }
  };

  const hidePanel = (panelId: string) => {
    setState((current) => ({
      ...current,
      ui: {
        ...current.ui,
        hiddenEditorPanels: Array.from(new Set([...current.ui.hiddenEditorPanels, panelId]))
      }
    }));
  };

  const showPanel = (panelId: string) => {
    setState((current) => ({
      ...current,
      ui: {
        ...current.ui,
        hiddenEditorPanels: current.ui.hiddenEditorPanels.filter((id) => id !== panelId)
      }
    }));
  };

  const restoreAllPanels = () => {
    setState((current) => ({ ...current, ui: { ...current.ui, hiddenEditorPanels: [] } }));
  };

  const updateSection = (sectionId: string, updater: (section: EditableSection) => EditableSection) => {
    if (!selected) return;
    updateQuote({
      sections: selected.sections.map((section) => (section.id === sectionId ? updater(section) : section))
    });
  };

  const sortedSections = selected ? [...selected.sections].sort((a, b) => a.order - b.order) : [];
  const activeSection = sortedSections.find((section) => section.id === activeSectionId) ?? sortedSections[0];
  const activeSectionIndex = activeSection ? sortedSections.findIndex((section) => section.id === activeSection.id) : -1;

  const addSection = () => {
    if (!selected) return;
    const sectionId = nanoid();
    updateQuote({
      sections: [
        ...selected.sections,
        {
          id: sectionId,
          title: "New Section",
          kind: "text",
          enabled: true,
          order: selected.sections.length + 1,
          body: "",
          entries: []
        }
      ]
    });
    setActiveSectionId(sectionId);
  };

  const removeSection = (sectionId: string) => {
    if (!selected) return;
    const nextSections = selected.sections
      .filter((section) => section.id !== sectionId)
      .sort((a, b) => a.order - b.order)
      .map((section, index) => ({ ...section, order: index + 1 }));
    updateQuote({ sections: nextSections });
    if (activeSectionId === sectionId) setActiveSectionId(nextSections[0]?.id ?? "");
  };

  const moveSection = (sectionId: string, direction: -1 | 1) => {
    if (!selected) return;
    const sections = [...selected.sections].sort((a, b) => a.order - b.order);
    const index = sections.findIndex((section) => section.id === sectionId);
    const target = index + direction;
    if (index < 0 || target < 0 || target >= sections.length) return;
    [sections[index], sections[target]] = [sections[target], sections[index]];
    updateQuote({ sections: sections.map((section, nextIndex) => ({ ...section, order: nextIndex + 1 })) });
  };

  const createQuote = () => {
    setState((current) => {
      const quote = makeQuotation(current.customers.find((c) => !c.archived)?.id, nextQuoteNumber(current));
      setSelectedId(quote.id);
      return {
        ...current,
        company: { ...current.company, nextQuoteNumber: current.company.nextQuoteNumber + 1 },
        quotations: [quote, ...current.quotations]
      };
    });
    setRelatedOpen(false);
  };

  const duplicateQuote = () => {
    if (!selected) return;
    setState((current) => {
      const quote: Quotation = {
        ...selected,
        id: nanoid(),
        quoteNumber: nextQuoteNumber(current),
        status: "draft",
        revision: 0,
        snapshot: undefined,
        parentQuoteId: selected.id,
        version: 1,
        updatedAt: now()
      };
      setSelectedId(quote.id);
      return {
        ...current,
        company: { ...current.company, nextQuoteNumber: current.company.nextQuoteNumber + 1 },
        quotations: [quote, ...current.quotations]
      };
    });
    setRelatedOpen(false);
  };

  const issueQuote = () => {
    if (!selected || validationErrors.length) return;
    const snapshotCustomer = customer
      ? {
          companyName: customer.companyName,
          contactPerson: customer.contactPerson,
          address: customer.address,
          email: customer.email,
          phone: customer.phone,
          gstin: customer.gstin
        }
      : undefined;
    updateQuote({
      status: "issued",
      customerSnapshot: snapshotCustomer,
      snapshot: { customer: snapshotCustomer!, company: state.company, issuedAt: now(), totals: calculateTotals(selected) }
    });
  };

  const reviseQuote = () => {
    if (!selected) return;
    const revised: Quotation = {
      ...selected,
      id: nanoid(),
      status: "draft",
      revision: selected.revision + 1,
      parentQuoteId: selected.id,
      snapshot: undefined,
      version: 1,
      updatedAt: now()
    };
    setState((current) => ({ ...current, quotations: [revised, ...current.quotations] }));
    setSelectedId(revised.id);
    setRelatedOpen(false);
  };

  const addCustomer = () => {
    const customer: Customer = {
      id: nanoid(),
      companyName: "New Customer",
      contactPerson: "",
      address: "",
      email: "",
      phone: "",
      archived: false,
      updatedAt: now()
    };
    setState((current) => ({ ...current, customers: [customer, ...current.customers] }));
  };

  const backToQuotations = () => {
    try {
      saveState(state);
      if (window.parent !== window) {
        for (const parentOrigin of MAIN_APP_ORIGINS) {
          window.parent.postMessage(
            { type: BACK_TO_HOME_MESSAGE },
            parentOrigin
          );
        }
        return;
      }
      window.location.href = "http://127.0.0.1:5174/";
    } catch {
      setSaveMessage("Local storage is full. Remove some uploaded images before leaving this page.");
    }
  };

  if (!state.signedIn) {
    return (
      <main className="auth">
        <section className="auth-panel">
          <ShieldCheck size={38} />
          <h1>Alpha Quote Studio</h1>
          <p>Controlled staff access for quotation drafting, revision and PDF issue.</p>
          <button className="primary" onClick={() => setState((current) => ({ ...current, signedIn: true }))}>
            Sign in as invited staff
          </button>
          <button className="ghost" onClick={() => alert("Password recovery is configured through Supabase Auth in hosted mode.")}>
            Password recovery
          </button>
        </section>
      </main>
    );
  }

  return (
    <main className="app-frame">
      <header className="topbar app-topbar">
        <button type="button" className="back-to-quotations" onClick={backToQuotations}>
          <ArrowLeft size={16} /> Back to Home
        </button>
        <div className="topbar-brand">
          <strong>{state.company.displayName}</strong>
          <span>{saveMessage}</span>
        </div>
        {selected ? (
          <>
            <div className="topbar-quote">
              <h1>{selected.quoteNumber}</h1>
              <p>{customer?.companyName ?? "No customer selected"} · {selected.status}</p>
            </div>
            <div className="actions">
              <button onClick={() => setRelatedOpen((open) => !open)}><FileText size={16} /> Related</button>
              <button onClick={createQuote}><Plus size={16} /> New quotation</button>
              <button onClick={duplicateQuote}><Copy size={16} /> Duplicate</button>
              <button onClick={reviseQuote}><RotateCcw size={16} /> Revise</button>
              <button onClick={() => updateQuote({ status: "archived" })}><Archive size={16} /> Archive</button>
              {pdfUrl ? (
                <a className="button primary" href={pdfUrl} download={`${selected.quoteNumber.replaceAll("/", "-")}.pdf`}>
                  <Download size={16} /> PDF
                </a>
              ) : (
                <button className="primary" type="button" disabled><Download size={16} /> PDF</button>
              )}
              <button onClick={() => setState((current) => ({ ...current, signedIn: false }))}>
                <LogOut size={16} /> Sign out
              </button>
            </div>
          </>
        ) : null}
      </header>

      <div className="shell">
      {relatedOpen ? (
        <section className="related-page">
          <div className="related-header">
            <div>
              <h2>Related</h2>
              <p>Previously worked quotations, revisions and PDF downloads are collected here.</p>
            </div>
            <button className="primary" onClick={createQuote}><Plus size={16} /> New quotation</button>
          </div>
          <div className="related-filters">
            <div className="search-row light">
              <Search size={16} />
              <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search quotes, customers or projects" />
            </div>
            <select value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="all">All statuses</option>
              <option value="draft">Draft</option>
              <option value="issued">Issued</option>
              <option value="archived">Archived</option>
            </select>
          </div>
          <div className="related-grid">
            {filtered.map((quotation) => {
              const linkedCustomer = state.customers.find((item) => item.id === quotation.customerId);
              const isActive = quotation.id === selected?.id;
              return (
                <article key={quotation.id} className={isActive ? "related-card active" : "related-card"}>
                  <div>
                    <strong>{quotation.quoteNumber}</strong>
                    <span>{linkedCustomer?.companyName ?? "No customer"}</span>
                    <small>{quotation.status} · Rev {quotation.revision} · Updated {new Date(quotation.updatedAt).toLocaleDateString("en-IN")}</small>
                  </div>
                  <div className="related-actions">
                    <button onClick={() => { setSelectedId(quotation.id); setRelatedOpen(false); }}>Open</button>
                    {isActive ? (
                      pdfUrl ? (
                        <a className="button" href={pdfUrl} download={`${quotation.quoteNumber.replaceAll("/", "-")}.pdf`}>
                          <Download size={16} /> PDF
                        </a>
                      ) : (
                        <button type="button" disabled><Download size={16} /> PDF</button>
                      )
                    ) : null}
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      ) : selected ? (
        <section className="workspace">
          <div className="split">
            <div className="editor">
              {hiddenPanels.length ? (
                <div className="hidden-panels-bar">
                  <strong>Hidden sections</strong>
                  <div>
                    {hiddenPanels.map((panelId) => {
                      const panel = editorPanels.find((item) => item.id === panelId);
                      return panel ? <button key={panel.id} onClick={() => showPanel(panel.id)}>Restore {panel.label}</button> : null;
                    })}
                    <button onClick={restoreAllPanels}>Restore all</button>
                  </div>
                </div>
              ) : null}

              {!isPanelHidden("company") ? <Panel title="Company Settings" onRemove={() => hidePanel("company")}>
                <Grid>
                  <Input label="Display name" value={state.company.displayName} onChange={(value) => setState((c) => ({ ...c, company: { ...c.company, displayName: value } }))} />
                  <Input label="Legal name" value={state.company.legalName} onChange={(value) => setState((c) => ({ ...c, company: { ...c.company, legalName: value } }))} />
                  <Input label="Email" value={state.company.email} onChange={(value) => setState((c) => ({ ...c, company: { ...c.company, email: value } }))} />
                  <Input label="Website" value={state.company.website} onChange={(value) => setState((c) => ({ ...c, company: { ...c.company, website: value } }))} />
                  <Input label="Signatory name" value={state.company.signatoryName} onChange={(value) => setState((c) => ({ ...c, company: { ...c.company, signatoryName: value } }))} />
                  <Input label="Signatory designation" value={state.company.signatoryDesignation} onChange={(value) => setState((c) => ({ ...c, company: { ...c.company, signatoryDesignation: value } }))} />
                </Grid>
                <Textarea label="Address" value={state.company.address} onChange={(value) => setState((c) => ({ ...c, company: { ...c.company, address: value } }))} />
              </Panel> : null}

              {!isPanelHidden("customers") ? <Panel title="Customers" onRemove={() => hidePanel("customers")}>
                <button onClick={addCustomer}><Plus size={16} /> Customer</button>
                <div className="customer-grid">
                  {state.customers.map((item) => (
                    <div className="mini-card" key={item.id}>
                      <Input label="Company" value={item.companyName} onChange={(value) => setState((current) => ({ ...current, customers: current.customers.map((c) => c.id === item.id ? { ...c, companyName: value, updatedAt: now() } : c) }))} />
                      <Input label="Contact person" value={item.contactPerson} onChange={(value) => setState((current) => ({ ...current, customers: current.customers.map((c) => c.id === item.id ? { ...c, contactPerson: value, updatedAt: now() } : c) }))} />
                      <Textarea label="Address" value={item.address} onChange={(value) => setState((current) => ({ ...current, customers: current.customers.map((c) => c.id === item.id ? { ...c, address: value, updatedAt: now() } : c) }))} />
                    </div>
                  ))}
                </div>
              </Panel> : null}

              {!isPanelHidden("metadata") ? <Panel title="Quotation Metadata" onRemove={() => hidePanel("metadata")}>
                <Grid>
                  <Input label="Quote number" value={selected.quoteNumber} onChange={(value) => updateQuote({ quoteNumber: value })} />
                  <label>
                    Customer
                    <select value={selected.customerId} onChange={(event) => updateQuote({ customerId: event.target.value })}>
                      {state.customers.filter((item) => !item.archived).map((item) => <option key={item.id} value={item.id}>{item.companyName}</option>)}
                    </select>
                  </label>
                  <Input label="Date" type="date" value={selected.date} onChange={(value) => updateQuote({ date: value })} />
                  <Input label="Panel/product" value={selected.panel} onChange={(value) => updateQuote({ panel: value })} />
                  <Input label="Project type" value={selected.projectType} onChange={(value) => updateQuote({ projectType: value })} />
                  <Input label="Site location" value={selected.siteLocation} onChange={(value) => updateQuote({ siteLocation: value })} />
                  <Input label="Subject" value={selected.subject} onChange={(value) => updateQuote({ subject: value })} />
                  <Input label="Validity" value={selected.validity} onChange={(value) => updateQuote({ validity: value })} />
                </Grid>
                <DigitalSignatureSection
                  selection={selected.signatureDataUrl}
                  previewDataUrl={uploadPreviewDataUrl || activeSignatureDataUrl}
                  uploadingPreview={Boolean(uploadPreviewDataUrl)}
                  defaultLoading={defaultSignatureLoading}
                  savedSignatureLoading={customSignatureLoading}
                  uploading={signatureUploading}
                  defaultError={defaultSignatureError}
                  assetError={signatureAssetError}
                  uploadError={signatureUploadError}
                  onUpload={handleSignatureUpload}
                  onRestoreDefault={() => {
                    setSignatureUploadError("");
                    setSignatureAssetError("");
                    updateQuote({ signatureDataUrl: DEFAULT_SIGNATURE_SELECTION });
                  }}
                />
              </Panel> : null}

              {!isPanelHidden("equipment") ? <Panel title="Equipment Information" onRemove={() => hidePanel("equipment")}>
                <Grid>
                  {Object.entries(selected.equipment).map(([key, value]) => (
                    <Input key={key} label={key.replace(/[A-Z]/g, " $&")} value={value} onChange={(next) => updateQuote({ equipment: { ...selected.equipment, [key]: next } })} />
                  ))}
                </Grid>
              </Panel> : null}

              {!isPanelHidden("abstract") ? <Panel title={`Quotation Abstract (${selected.rows.length} / 10 rows)`} onRemove={() => hidePanel("abstract")}>
                <div className="table-toolbar">
                  <button disabled={selected.rows.length >= 10} onClick={() => updateQuote({ rows: [...selected.rows, makeRow(selected.columns)] })}><Plus size={16} /> Row</button>
                  <button disabled={selected.columns.length >= 8} onClick={() => {
                    const column: QuoteColumn = { id: nanoid(), header: "Custom", type: "text", role: "none", width: 10 };
                    updateQuote({
                      columns: [...selected.columns, column],
                      rows: selected.rows.map((row) => ({ ...row, cells: { ...row.cells, [column.id]: { value: "", kind: "blank" } } }))
                    });
                  }}><Plus size={16} /> Column</button>
                </div>
                <div className="quote-table">
                  <div className="table-row header">
                    {selected.columns.map((column, index) => (
                      <input
                        key={column.id}
                        style={{ width: `${column.width}%` }}
                        value={column.header}
                        onChange={(event) => updateQuote({ columns: selected.columns.map((item) => item.id === column.id ? { ...item, header: event.target.value } : item) })}
                        onBlur={() => {
                          if (index > 5 && !column.header.trim()) updateQuote({ columns: selected.columns.filter((item) => item.id !== column.id) });
                        }}
                      />
                    ))}
                    <span className="icon header-spacer" aria-hidden="true" />
                  </div>
                  {selected.rows.map((row, rowIndex) => (
                    <div className="table-row" key={row.id}>
                      {selected.columns.map((column) => (
                        <input
                          key={column.id}
                          style={{ width: `${column.width}%` }}
                          value={column.role === "serial" ? String(rowIndex + 1) : row.cells[column.id]?.value ?? ""}
                          disabled={column.role === "serial" || column.role === "amount"}
                          onChange={(event) => updateQuote({ rows: selected.rows.map((item) => item.id === row.id ? { ...item, cells: { ...item.cells, [column.id]: { value: event.target.value, kind: event.target.value ? "priced" : "blank" } } } : item) })}
                        />
                      ))}
                      <button className="icon" onClick={() => updateQuote({ rows: selected.rows.filter((item) => item.id !== row.id) })} title="Delete row">
                        <Trash2 size={15} />
                      </button>
                    </div>
                  ))}
                </div>
                {totals ? <p className="totals">Subtotal {formatter.format(Number(totals.subtotal))} · Grand total {formatter.format(Number(totals.grandTotal))}</p> : null}
              </Panel> : null}

              {!isPanelHidden("sections") ? <Panel title="Sections, Technical Details And Images" onRemove={() => hidePanel("sections")}>
                <div className="section-manager-head">
                  <p>Build each PDF section in one place. Edit product descriptions, upload images, and construct technical specification tables with custom rows and columns.</p>
                  <button onClick={addSection}><Plus size={16} /> Section</button>
                </div>
                <div className="section-workbench">
                  <div className="section-list" aria-label="Quotation sections">
                    {sortedSections.map((section, sectionIndex) => (
                      <button
                        key={section.id}
                        className={section.id === activeSection?.id ? "section-list-item active" : "section-list-item"}
                        onClick={() => setActiveSectionId(section.id)}
                      >
                        <span>{sectionIndex + 1}. {section.title || "Untitled section"}</span>
                        <small>{section.enabled ? "Shown" : "Hidden"} · {section.kind === "specifications" ? "Flexible specification table" : section.kind === "product-images" ? "Image gallery" : section.kind === "product-description" ? "Product details" : section.kind === "grouped" || section.tableGroups?.length && !section.kind ? "Grouped table" : "Text / list"}</small>
                      </button>
                    ))}
                  </div>
                  {activeSection ? (
                    <div className="section-detail">
                      <div className="section-detail-head">
                        <div>
                          <strong>{activeSection.title || "Untitled section"}</strong>
                          <small>Position {activeSectionIndex + 1} of {sortedSections.length}</small>
                        </div>
                        <div className="section-actions">
                          <button disabled={activeSectionIndex === 0} onClick={() => moveSection(activeSection.id, -1)}>Up</button>
                          <button disabled={activeSectionIndex === sortedSections.length - 1} onClick={() => moveSection(activeSection.id, 1)}>Down</button>
                          <button onClick={() => updateSection(activeSection.id, (item) => ({ ...item, enabled: !item.enabled }))}>
                            {activeSection.enabled ? "Hide" : "Show"}
                          </button>
                          <button onClick={() => removeSection(activeSection.id)}><Trash2 size={15} /> Delete</button>
                        </div>
                      </div>
                      <Grid>
                        <Input label="Section title" value={activeSection.title} onChange={(value) => updateSection(activeSection.id, (item) => ({ ...item, title: value }))} />
                        <label>
                          Section format
                          <select
                            value={activeSection.kind ?? (activeSection.tableGroups?.length ? "grouped" : "text")}
                            onChange={(event) => {
                              const kind = event.target.value as NonNullable<EditableSection["kind"]>;
                              updateSection(activeSection.id, (item) => ({
                                ...item,
                                kind,
                                tableGroups: kind === "grouped" && !item.tableGroups?.length
                                  ? [{ id: nanoid(), title: "New Group", rows: [{ id: nanoid(), label: "Requirement", description: "Description" }] }]
                                  : item.tableGroups,
                                specGroups: kind === "specifications" && !item.specGroups?.length ? [makeSpecGroup()] : item.specGroups
                              }));
                            }}
                          >
                            <option value="text">Text / list</option>
                            <option value="grouped">Grouped precautions table</option>
                            <option value="specifications">Technical specification table</option>
                            <option value="product-description">Product specification / description</option>
                            <option value="product-images">Product image gallery</option>
                          </select>
                        </label>
                      </Grid>
                      {!(["product-description", "product-images"].includes(activeSection.kind ?? "")) && (
                        <Textarea label="Paragraph before content" value={activeSection.body ?? ""} onChange={(value) => updateSection(activeSection.id, (item) => ({ ...item, body: value }))} />
                      )}
                      {activeSection.kind === "specifications" ? (
                        <SpecificationTableEditor
                          groups={activeSection.specGroups ?? []}
                          onChange={(specGroups) => updateSection(activeSection.id, (item) => ({ ...item, specGroups }))}
                        />
                      ) : activeSection.kind === "product-description" ? (
                        <div className="section-special-content">
                          <p>Edit the product features and description shown in this section of the PDF. Use a separate line for each point.</p>
                          <Textarea label="Product features (one per line)" value={selected.productDescription.join("\n")} onChange={(value) => updateQuote({ productDescription: value.split("\n") })} />
                        </div>
                      ) : activeSection.kind === "product-images" ? (
                        <div className="section-special-content">
                          <p>Upload product photos or technical diagrams. The captions and image order are reflected in the PDF.</p>
                          <label className="image-upload-field">
                            <span><Plus size={16} /> Add product images</span>
                            <input type="file" accept="image/png,image/jpeg,image/webp" multiple onChange={async (event) => {
                              const input = event.currentTarget;
                              const files = Array.from(input.files ?? []);
                              if (!files.length) return;
                              try {
                                const images: ProductImage[] = await Promise.all(files.map(async (file) => ({
                                  id: nanoid(), caption: file.name, dataUrl: await fileToDataUrl(file)
                                })));
                                // Append rather than replace existing images on subsequent uploads.
                                setState((current) => ({ ...current, quotations: current.quotations.map((quotation) => (
                                  quotation.id === selected.id ? { ...quotation, productImages: [...quotation.productImages, ...images], updatedAt: now(), version: quotation.version + 1 } : quotation
                                )) }));
                              } catch (error) {
                                setSaveMessage(error instanceof Error ? error.message : "Could not add product images.");
                              } finally { input.value = ""; }
                            }} />
                          </label>
                          {selected.productImages.length ? (
                            <div className="product-image-grid">
                              {selected.productImages.map((image, imageIndex) => (
                                <div className="product-image-item" key={image.id}>
                                  <img src={image.dataUrl} alt={image.caption} />
                                  <input aria-label="Image caption" value={image.caption} onChange={(event) => updateQuote({ productImages: selected.productImages.map((item) => item.id === image.id ? { ...item, caption: event.target.value } : item) })} />
                                  <div className="image-item-actions">
                                    <button type="button" disabled={imageIndex === 0} onClick={() => { const images = [...selected.productImages]; [images[imageIndex - 1], images[imageIndex]] = [images[imageIndex], images[imageIndex - 1]]; updateQuote({ productImages: images }); }}>Up</button>
                                    <button type="button" disabled={imageIndex === selected.productImages.length - 1} onClick={() => { const images = [...selected.productImages]; [images[imageIndex + 1], images[imageIndex]] = [images[imageIndex], images[imageIndex + 1]]; updateQuote({ productImages: images }); }}>Down</button>
                                    <button type="button" title={`Remove ${image.caption}`} aria-label={`Remove ${image.caption}`} onClick={() => updateQuote({ productImages: selected.productImages.filter((item) => item.id !== image.id) })}><Trash2 size={15} /></button>
                                  </div>
                                </div>
                              ))}
                            </div>
                          ) : <div className="empty compact-empty">No product images uploaded.</div>}
                        </div>
                      ) : (activeSection.kind === "grouped" || (!activeSection.kind && activeSection.tableGroups?.length)) ? (
                        <div className="grouped-table-editor">
                          <div className="section-subhead">
                            <strong>Table groups / sub-sections</strong>
                            <button onClick={() => updateSection(activeSection.id, (item) => ({ ...item, tableGroups: [...(item.tableGroups ?? []), { id: nanoid(), title: "New Group", rows: [{ id: nanoid(), label: "Requirement", description: "Description" }] }] }))}>
                              <Plus size={16} /> Group
                            </button>
                          </div>
                          {(activeSection.tableGroups ?? []).map((group, groupIndex) => (
                            <div className="table-group-card" key={group.id}>
                              <div className="table-group-head">
                                <Input label="Group / left table header" value={group.title} onChange={(value) => updateSection(activeSection.id, (item) => ({ ...item, tableGroups: (item.tableGroups ?? []).map((entry) => entry.id === group.id ? { ...entry, title: value } : entry) }))} />
                                <div className="section-actions compact">
                                  <button disabled={groupIndex === 0} onClick={() => updateSection(activeSection.id, (item) => {
                                    const groups = [...(item.tableGroups ?? [])];
                                    [groups[groupIndex - 1], groups[groupIndex]] = [groups[groupIndex], groups[groupIndex - 1]];
                                    return { ...item, tableGroups: groups };
                                  })}>Up</button>
                                  <button disabled={groupIndex === (activeSection.tableGroups ?? []).length - 1} onClick={() => updateSection(activeSection.id, (item) => {
                                    const groups = [...(item.tableGroups ?? [])];
                                    [groups[groupIndex + 1], groups[groupIndex]] = [groups[groupIndex], groups[groupIndex + 1]];
                                    return { ...item, tableGroups: groups };
                                  })}>Down</button>
                                  <button onClick={() => updateSection(activeSection.id, (item) => ({ ...item, tableGroups: (item.tableGroups ?? []).filter((entry) => entry.id !== group.id) }))}><Trash2 size={15} /> Group</button>
                                </div>
                              </div>
                              {group.rows.map((row, rowIndex) => (
                                <div className="table-subrow" key={row.id}>
                                  <Input label="Sub-row title" value={row.label} onChange={(value) => updateSection(activeSection.id, (item) => ({ ...item, tableGroups: (item.tableGroups ?? []).map((entry) => entry.id === group.id ? { ...entry, rows: entry.rows.map((subrow) => subrow.id === row.id ? { ...subrow, label: value } : subrow) } : entry) }))} />
                                  <Textarea label="Description" value={row.description} onChange={(value) => updateSection(activeSection.id, (item) => ({ ...item, tableGroups: (item.tableGroups ?? []).map((entry) => entry.id === group.id ? { ...entry, rows: entry.rows.map((subrow) => subrow.id === row.id ? { ...subrow, description: value } : subrow) } : entry) }))} />
                                  <div className="subrow-actions">
                                    <button disabled={rowIndex === 0} onClick={() => updateSection(activeSection.id, (item) => ({ ...item, tableGroups: (item.tableGroups ?? []).map((entry) => {
                                      if (entry.id !== group.id) return entry;
                                      const rows = [...entry.rows];
                                      [rows[rowIndex - 1], rows[rowIndex]] = [rows[rowIndex], rows[rowIndex - 1]];
                                      return { ...entry, rows };
                                    }) }))}>Up</button>
                                    <button disabled={rowIndex === group.rows.length - 1} onClick={() => updateSection(activeSection.id, (item) => ({ ...item, tableGroups: (item.tableGroups ?? []).map((entry) => {
                                      if (entry.id !== group.id) return entry;
                                      const rows = [...entry.rows];
                                      [rows[rowIndex + 1], rows[rowIndex]] = [rows[rowIndex], rows[rowIndex + 1]];
                                      return { ...entry, rows };
                                    }) }))}>Down</button>
                                    <button onClick={() => updateSection(activeSection.id, (item) => ({ ...item, tableGroups: (item.tableGroups ?? []).map((entry) => entry.id === group.id ? { ...entry, rows: entry.rows.filter((subrow) => subrow.id !== row.id) } : entry) }))}><Trash2 size={15} /></button>
                                  </div>
                                </div>
                              ))}
                              <button onClick={() => updateSection(activeSection.id, (item) => ({ ...item, tableGroups: (item.tableGroups ?? []).map((entry) => entry.id === group.id ? { ...entry, rows: [...entry.rows, { id: nanoid(), label: "Requirement", description: "Description" }] } : entry) }))}>
                                <Plus size={16} /> Sub-section
                              </button>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <Textarea label="List items, one per line" value={activeSection.entries.join("\n")} onChange={(value) => updateSection(activeSection.id, (item) => ({ ...item, entries: value.split("\n") }))} />
                      )}
                    </div>
                  ) : <div className="empty">Add a section to begin.</div>}
                </div>
                <Textarea label="Closing statement" value={selected.closingStatement} onChange={(value) => updateQuote({ closingStatement: value })} />
              </Panel> : null}

              {!isPanelHidden("validation") ? <Panel title="Validation And Issue" onRemove={() => hidePanel("validation")}>
                {validateRows(selected).map((error) => <p className="error" key={error}>{error}</p>)}
                {validationErrors.length ? validationErrors.map((error) => <p className="error" key={error}>{error}</p>) : <p className="ok">Ready to issue in local review mode.</p>}
                <button className="primary" disabled={validationErrors.length > 0 || selected.status === "issued"} onClick={issueQuote}>
                  <Save size={16} /> Issue quotation
                </button>
              </Panel> : null}
            </div>

            <div className="preview">
              {pdfUrl ? <iframe title="PDF preview" src={pdfUrl} /> : <div className="empty">PDF preview is generating.</div>}
            </div>
          </div>
        </section>
      ) : (
        <section className="empty">
          <button onClick={() => setState(resetState())}>Reset demo data</button>
        </section>
      )}
      </div>
    </main>
  );
}

function Panel({ title, children, onRemove }: { title: string; children: React.ReactNode; onRemove?: () => void }) {
  return (
    <section className="panel">
      <div className="panel-heading">
        <h2>{title}</h2>
        {onRemove ? (
          <button className="panel-remove" onClick={onRemove}>
            <Trash2 size={15} /> Remove
          </button>
        ) : null}
      </div>
      {children}
    </section>
  );
}

function Grid({ children }: { children: React.ReactNode }) {
  return <div className="grid">{children}</div>;
}

function Input({ label, value, onChange, type = "text" }: { label: string; value: string; onChange: (value: string) => void; type?: string }) {
  return <label>{label}<input type={type} value={value} onChange={(event) => onChange(event.target.value)} /></label>;
}

function Textarea({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return <label>{label}<textarea value={value} onChange={(event) => onChange(event.target.value)} /></label>;
}
