import { useAuth } from "../../b2bSession";
import Decimal from "decimal.js";
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  Check,
  ChevronLeft,
  ChevronRight,
  Copy,
  Download,
  Eye,
  FilePlus2,
  FileText,
  LayoutDashboard,
  LoaderCircle,
  Plus,
  RefreshCw,
  Save,
  Search,
  Settings,
  ShoppingCart,
  Trash2,
  Truck,
  Upload,
  X,
} from "lucide-react";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type FormEvent,
  type ReactNode,
} from "react";
import { createPurchaseOrderApi } from "./api";
import defaultLogoUrl from "./assets/alpha-logo-header-v1.png";
import type {
  AssetPurpose,
  CompanySettings,
  DashboardResponse,
  MaterialItem,
  OrderStatus,
  PurchaseOrderDocument,
  PurchaseOrderListResponse,
  PurchaseOrderResponse,
  Supplier,
  SupplierSnapshot,
  TermItem,
  User,
} from "./types";
import "./purchase-order.css";

type ModuleSection =
  | "dashboard"
  | "builder"
  | "saved"
  | "suppliers"
  | "terms"
  | "settings";

type Props = {
  user: User;
  onBackToHome: () => void;
};

const EMPTY_SUPPLIER: SupplierSnapshot = {
  companyName: "",
  contactPerson: "",
  gstin: "",
  includeGstin: true,
  address: "",
  city: "",
  state: "",
  postalCode: "",
  country: "India",
  email: "",
  phone: "",
  notes: "",
};

const TERM_WARNINGS = [
  "Clause 7 refers to Force Majeure clause 10; Force Majeure is clause 8.",
  "Clauses 11 and 12 duplicate the same risk wording.",
  "The 28 December 2026 delivery date is historical.",
  "The 50% advance and balance-before-dispatch payment terms are historical.",
  "Penalty wording refers both to each part-week and rounding to the nearest week.",
  "Freight and insurance responsibilities across clauses 2, 10 and 15 should be checked together.",
  "The subject refers to outdoor panels while the reference material contains indoor and outdoor panels.",
  "The technical current or fault-rating notation is inconsistent in the source material.",
  "Company registration identifiers require verification.",
  "Some wording in the scanned source is unclear and requires authorized review.",
];

const UNIT_OPTIONS = ["Nos", "Set", "Lot", "Mtr", "Sq.m", "Kg", "Each"];
const PAGE_TITLES = [
  "Purchase Order Details",
  "Material Details",
  "Terms & Conditions",
] as const;

function isAdmin(role: string): boolean {
  return ["admin", "super_admin"].includes(role.toLowerCase());
}

function makeId(): string {
  return globalThis.crypto?.randomUUID?.() || `po-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function today(): string {
  const date = new Date();
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

function formatMoney(value: Decimal.Value): string {
  const [whole, cents] = new Decimal(value || 0).toFixed(2).split(".");
  const digits = whole.replace("-", "");
  const prefix = whole.startsWith("-") ? "-" : "";
  if (digits.length <= 3) return `${prefix}${digits}.${cents}`;
  const last = digits.slice(-3);
  let rest = digits.slice(0, -3);
  const groups: string[] = [];
  while (rest.length > 2) {
    groups.unshift(rest.slice(-2));
    rest = rest.slice(0, -2);
  }
  if (rest) groups.unshift(rest);
  return `${prefix}${groups.join(",")},${last}.${cents}`;
}

function decimalProduct(quantity: string, rate: string): Decimal {
  try {
    return new Decimal(quantity || "0")
      .mul(rate || "0")
      .toDecimalPlaces(2, Decimal.ROUND_HALF_UP);
  } catch {
    return new Decimal(0);
  }
}

function effectiveAmount(item: MaterialItem): Decimal {
  if (item.manualAmountOverride === null) {
    return decimalProduct(item.quantity, item.unitRate);
  }
  try {
    return new Decimal(item.manualAmountOverride || "0").toDecimalPlaces(
      2,
      Decimal.ROUND_HALF_UP,
    );
  } catch {
    return new Decimal(0);
  }
}

function financialInputError(document: PurchaseOrderDocument): string {
  for (const [index, item] of document.materials.entries()) {
    for (const [label, value] of [
      ["quantity", item.quantity],
      ["unit rate", item.unitRate],
      ...(item.manualAmountOverride === null
        ? []
        : [["manual amount override", item.manualAmountOverride] as const]),
    ]) {
      if (!value.trim()) return `Enter the ${label} for material row ${index + 1}.`;
      try {
        const amount = new Decimal(value);
        if (!amount.isFinite() || amount.isNegative()) {
          return `Enter a valid non-negative ${label} for material row ${index + 1}.`;
        }
      } catch {
        return `Enter a valid non-negative ${label} for material row ${index + 1}.`;
      }
    }
  }
  return "";
}

function documentFromSettings(settings: CompanySettings): PurchaseOrderDocument {
  return {
    purchaseOrderNumber: "",
    purchaseOrderDate: today(),
    salutation: settings.defaultSalutation,
    subject: "",
    reference: "",
    introduction: settings.defaultIntroduction,
    company: { ...settings.company },
    supplier: { ...EMPTY_SUPPLIER },
    supplierId: null,
    closingParagraphs: [...settings.closingParagraphs],
    materials: [],
    terms: settings.terms.map((term) => ({ ...term })),
    projectTermsReviewed: false,
  };
}

function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

function safeFilename(value: string): string {
  const cleaned = value.trim().replace(/[<>:"/\\|?*\x00-\x1f]+/g, "_").replace(/[. ]+$/g, "");
  return `Purchase_Order_${cleaned || "Draft"}.pdf`;
}

function TermsEditor({
  terms,
  onChange,
  disabled = false,
  onRestore,
}: {
  terms: TermItem[];
  onChange: (terms: TermItem[]) => void;
  disabled?: boolean;
  onRestore?: () => void;
}) {
  function move(index: number, direction: -1 | 1) {
    const target = index + direction;
    if (target < 0 || target >= terms.length) return;
    const next = [...terms];
    [next[index], next[target]] = [next[target], next[index]];
    onChange(next);
  }

  return (
    <div className="po-terms-editor">
      <div className="po-toolbar">
        <button type="button" className="po-button secondary" disabled={disabled} onClick={() => onChange(terms.map((term) => ({ ...term, selected: true })))}>
          <Check size={16} /> Select all
        </button>
        <button type="button" className="po-button secondary" disabled={disabled} onClick={() => onChange(terms.map((term) => ({ ...term, selected: false })))}>
          Clear all
        </button>
        <button type="button" className="po-button secondary" disabled={disabled} onClick={() => onChange([...terms, { id: makeId(), title: "", description: "", selected: true }])}>
          <Plus size={16} /> Add new term
        </button>
        {onRestore && (
          <button type="button" className="po-button secondary" disabled={disabled} onClick={onRestore}>
            Restore defaults
          </button>
        )}
      </div>
      {terms.map((term, index) => (
        <article className={`po-term-card ${term.selected ? "" : "is-unselected"}`} key={term.id}>
          <div className="po-term-actions">
            <label className="po-check-label">
              <input
                type="checkbox"
                checked={term.selected}
                disabled={disabled}
                onChange={(event) => onChange(terms.map((item) => item.id === term.id ? { ...item, selected: event.target.checked } : item))}
              />
              Include
            </label>
            <span className="po-term-number">{index + 1}</span>
            <button type="button" title="Move up" aria-label="Move term up" disabled={disabled || index === 0} onClick={() => move(index, -1)}><ArrowUp size={15} /></button>
            <button type="button" title="Move down" aria-label="Move term down" disabled={disabled || index === terms.length - 1} onClick={() => move(index, 1)}><ArrowDown size={15} /></button>
            <button type="button" title="Delete term" aria-label="Delete term" disabled={disabled} onClick={() => onChange(terms.filter((item) => item.id !== term.id))}><Trash2 size={15} /></button>
          </div>
          <label className="po-field">
            <span>Term heading</span>
            <input
              value={term.title}
              disabled={disabled}
              onChange={(event) => onChange(terms.map((item) => item.id === term.id ? { ...item, title: event.target.value } : item))}
            />
          </label>
          <label className="po-field">
            <span>Term description</span>
            <textarea
              rows={Math.min(10, Math.max(3, term.description.split("\n").length))}
              value={term.description}
              disabled={disabled}
              onChange={(event) => onChange(terms.map((item) => item.id === term.id ? { ...item, description: event.target.value } : item))}
            />
          </label>
        </article>
      ))}
    </div>
  );
}

export default function PurchaseOrderModule({ user, onBackToHome }: Props) {
  const { getToken } = useAuth();
  const api = useMemo(() => createPurchaseOrderApi(getToken), [getToken]);
  const admin = isAdmin(user.role);
  const [section, setSection] = useState<ModuleSection>("dashboard");
  const [settings, setSettings] = useState<CompanySettings | null>(null);
  const [defaultSettings, setDefaultSettings] = useState<CompanySettings | null>(null);
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [document, setDocument] = useState<PurchaseOrderDocument | null>(null);
  const [orderId, setOrderId] = useState<number | null>(null);
  const [orderStatus, setOrderStatus] = useState<OrderStatus>("DRAFT");
  const [page, setPage] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [savingStatus, setSavingStatus] = useState("All changes saved");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [settingsError, setSettingsError] = useState("");
  const [dashboardError, setDashboardError] = useState("");
  const [supplierError, setSupplierError] = useState("");
  const [ordersError, setOrdersError] = useState("");
  const [dashboardLoading, setDashboardLoading] = useState(true);
  const [settingsLoading, setSettingsLoading] = useState(false);
  const [supplierLoading, setSupplierLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [assetPreviews, setAssetPreviews] = useState<Record<number, string>>({});
  const saveContextRef = useRef<{ id: number | null }>({ id: null });
  const statusRef = useRef<OrderStatus>("DRAFT");
  const revisionRef = useRef(0);
  const queueRef = useRef<Promise<void>>(Promise.resolve());
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [supplierSearch, setSupplierSearch] = useState("");
  const [editingSupplierId, setEditingSupplierId] = useState<number | null>(null);
  const [supplierForm, setSupplierForm] = useState<SupplierSnapshot>({ ...EMPTY_SUPPLIER });
  const [orders, setOrders] = useState<PurchaseOrderListResponse | null>(null);
  const [orderSearch, setOrderSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<OrderStatus | "">("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [listPage, setListPage] = useState(1);
  const [listLoading, setListLoading] = useState(false);
  const [settingsSaving, setSettingsSaving] = useState(false);

  const refreshDashboard = useCallback(async () => {
    setDashboardLoading(true);
    try {
      const result = await api.dashboard();
      setDashboard(result);
      setDashboardError("");
    } catch (caught) {
      setDashboard(null);
      setDashboardError(caught instanceof Error ? caught.message : "Unable to load Purchase Order dashboard.");
    } finally {
      setDashboardLoading(false);
    }
  }, [api]);

  const refreshSuppliers = useCallback(async (search = "") => {
    setSupplierLoading(true);
    try {
      const result = await api.listSuppliers(search, true);
      setSuppliers(result.items);
      setSupplierError("");
    } catch (caught) {
      setSupplierError(caught instanceof Error ? caught.message : "Unable to load suppliers.");
    } finally {
      setSupplierLoading(false);
    }
  }, [api]);

  const loadOrders = useCallback(async (targetPage = listPage) => {
    setListLoading(true);
    try {
      const result = await api.listOrders({
        search: orderSearch,
        status: statusFilter,
        fromDate,
        toDate,
        page: targetPage,
        pageSize: 10,
      });
      setOrders(result);
      setOrdersError("");
    } catch (caught) {
      setOrders(null);
      setOrdersError(caught instanceof Error ? caught.message : "Unable to load saved Purchase Orders.");
    } finally {
      setListLoading(false);
    }
  }, [api, fromDate, listPage, orderSearch, statusFilter, toDate]);

  const loadSettings = useCallback(async (isActive: () => boolean = () => true) => {
    if (isActive()) setSettingsLoading(true);
    if (isActive()) setSettingsError("");
    try {
      const result = await api.settings();
      if (isActive()) setSettings(result);
    } catch (caught) {
      if (isActive()) setSettingsError(caught instanceof Error ? caught.message : "Unable to load Purchase Order settings.");
    } finally {
      if (isActive()) setSettingsLoading(false);
    }
  }, [api]);

  useEffect(() => {
    let active = true;
    void loadSettings(() => active);
    void api.defaults()
      .then((defaults) => {
        if (active) setDefaultSettings(defaults);
      })
      .catch((caught: unknown) => {
        if (active) setSettingsError(caught instanceof Error ? caught.message : "Unable to load default Purchase Order settings.");
      });
    void refreshDashboard();
    void refreshSuppliers("");
    return () => { active = false; };
  }, [api, loadSettings, refreshDashboard, refreshSuppliers]);

  useEffect(() => {
    if (section !== "saved") return;
    const timer = window.setTimeout(() => void loadOrders(listPage), 250);
    return () => window.clearTimeout(timer);
  }, [section, listPage, loadOrders]);

  useEffect(() => {
    if (section !== "builder" || !document || !dirty || statusRef.current !== "DRAFT") return;
    const invalidFinancialInput = financialInputError(document);
    if (invalidFinancialInput) {
      setSavingStatus("Unsaved changes — finish numeric fields to autosave");
      return;
    }
    const timer = window.setTimeout(() => {
      setSavingStatus("Saving...");
      void persistOrder("DRAFT").catch((caught: unknown) => {
        setSavingStatus("Autosave failed — retry or use Save Draft");
        setError(caught instanceof Error ? caught.message : "Purchase Order autosave failed.");
      });
    }, 900);
    return () => window.clearTimeout(timer);
  }, [section, document, dirty, api]);

  useEffect(() => {
    const ids = new Set<number>();
    [
      settings?.company.logoAssetId,
      settings?.company.sealAssetId,
      settings?.company.signatureAssetId,
      document?.company.logoAssetId,
      document?.company.sealAssetId,
      document?.company.signatureAssetId,
    ].forEach((id) => { if (id) ids.add(id); });
    let active = true;
    const urls: string[] = [];
    Promise.all([...ids].map(async (id) => {
      try {
        const blob = await api.asset(id);
        const url = URL.createObjectURL(blob);
        urls.push(url);
        return [id, url] as const;
      } catch {
        return null;
      }
    })).then((entries) => {
      if (active) {
        setAssetPreviews((current) => ({
          ...current,
          ...Object.fromEntries(entries.filter((entry): entry is readonly [number, string] => entry !== null)),
        }));
      }
    });
    return () => {
      active = false;
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [
    api,
    settings?.company.logoAssetId,
    settings?.company.sealAssetId,
    settings?.company.signatureAssetId,
    document?.company.logoAssetId,
    document?.company.sealAssetId,
    document?.company.signatureAssetId,
  ]);

  function updateDocument(change: (current: PurchaseOrderDocument) => PurchaseOrderDocument) {
    setDocument((current) => current ? change(current) : current);
    revisionRef.current += 1;
    setDirty(true);
    setSavingStatus("Unsaved changes");
    setError("");
  }

  async function startNewOrder() {
    let currentSettings = settings;
    if (!currentSettings) {
      setSettingsLoading(true);
      setSettingsError("");
      setError("");
      try {
        currentSettings = await api.settings();
        setSettings(currentSettings);
      } catch (caught) {
        const message = caught instanceof Error ? caught.message : "Unable to load Purchase Order settings.";
        setSettingsError(message);
        setError(message);
        return;
      } finally {
        setSettingsLoading(false);
      }
    }
    saveContextRef.current = { id: null };
    statusRef.current = "DRAFT";
    setOrderId(null);
    setOrderStatus("DRAFT");
    setDocument(documentFromSettings(currentSettings));
    revisionRef.current += 1;
    setDirty(false);
    setSavingStatus("Unsaved changes");
    setPage(0);
    setSection("builder");
    setError("");
    setNotice("");
  }

  async function openOrder(id: number) {
    setBusy(true);
    setError("");
    try {
      const result = await api.getOrder(id);
      saveContextRef.current = { id: result.id };
      statusRef.current = result.status;
      setOrderId(result.id);
      setOrderStatus(result.status);
      setDocument(result.document);
      revisionRef.current += 1;
      setDirty(false);
      setSavingStatus("All changes saved");
      setPage(0);
      setSection("builder");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to open Purchase Order.");
    } finally {
      setBusy(false);
    }
  }

  function persistOrder(nextStatus: OrderStatus): Promise<PurchaseOrderResponse> {
    if (!document) return Promise.reject(new Error("Create or open a Purchase Order first."));
    const invalidFinancialInput = financialInputError(document);
    if (invalidFinancialInput) return Promise.reject(new Error(invalidFinancialInput));
    if (nextStatus !== "DRAFT" && !document.projectTermsReviewed) {
      return Promise.reject(new Error("Confirm that project-specific contractual terms were reviewed before issuing the Purchase Order."));
    }
    const snapshot = JSON.parse(JSON.stringify(document)) as PurchaseOrderDocument;
    const revision = revisionRef.current;
    const saveContext = saveContextRef.current;
    const previousStatus = statusRef.current;
    statusRef.current = nextStatus;
    setOrderStatus(nextStatus);
    setSavingStatus("Saving...");
    const task = queueRef.current.then(async () => {
      const currentId = saveContext.id;
      const result = currentId
        ? await api.updateOrder(currentId, snapshot, nextStatus)
        : await api.createOrder(snapshot, nextStatus);
      saveContext.id = result.id;
      if (saveContextRef.current === saveContext) {
        setOrderId(result.id);
        if (revisionRef.current === revision) {
          setDocument(result.document);
          setDirty(false);
          setSavingStatus("All changes saved");
          setNotice("Purchase Order saved.");
        } else {
          setDirty(true);
          setSavingStatus("Unsaved changes");
        }
        setError("");
        setOrderStatus(nextStatus);
        statusRef.current = nextStatus;
      }
      void refreshDashboard();
      return result;
    });
    queueRef.current = task.then(() => undefined, () => undefined);
    return task.catch((caught: unknown) => {
      if (saveContextRef.current === saveContext && statusRef.current === nextStatus) {
        statusRef.current = previousStatus;
        setOrderStatus(previousStatus);
      }
      throw caught;
    });
  }

  async function saveOrder(nextStatus: OrderStatus) {
    if (nextStatus !== "DRAFT" && !window.confirm("Issue this Purchase Order? Confirm that its project-specific terms, dates, supplier details, and commercial clauses have been reviewed.")) return;
    setBusy(true);
    setError("");
    try {
      await persistOrder(nextStatus);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save Purchase Order.");
      setSavingStatus(nextStatus === "DRAFT" ? "Autosave failed — retry or use Save Draft" : "Unsaved changes");
    } finally {
      setBusy(false);
    }
  }

  async function openPdfPreview(loadPdf: () => Promise<Blob>) {
    const previewWindow = window.open("about:blank", "_blank");
    if (!previewWindow) {
      setError("Allow pop-ups to preview the PDF, or use Download PDF.");
      return;
    }
    setError("");
    try {
      const blob = await loadPdf();
      const url = URL.createObjectURL(blob);
      previewWindow.location.href = url;
      window.setTimeout(() => URL.revokeObjectURL(url), 120_000);
    } catch (caught) {
      previewWindow.close();
      setError(caught instanceof Error ? caught.message : "Unable to preview PDF.");
    }
  }

  function previewDocument(target: PurchaseOrderDocument) {
    return openPdfPreview(() => api.preview(target));
  }

  async function downloadOrder(id: number, number: string) {
    setError("");
    try {
      const blob = await api.download(id);
      downloadBlob(blob, safeFilename(number));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to download PDF.");
    }
  }

  async function previewSavedOrder(id: number) {
    return openPdfPreview(() => api.download(id));
  }

  async function duplicateOrder(id: number) {
    setError("");
    setBusy(true);
    try {
      const result = await api.duplicateOrder(id);
      saveContextRef.current = { id: result.id };
      statusRef.current = "DRAFT";
      setOrderId(result.id);
      setOrderStatus("DRAFT");
      setDocument(result.document);
      setDirty(false);
      setSavingStatus("All changes saved");
      setSection("builder");
      setPage(0);
      await refreshDashboard();
      setNotice("Independent draft created from the selected Purchase Order.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to duplicate Purchase Order.");
    } finally {
      setBusy(false);
    }
  }

  async function removeOrder(id: number) {
    if (!window.confirm("Delete this Purchase Order permanently? This cannot be undone.")) return;
    setError("");
    try {
      await api.deleteOrder(id);
      await loadOrders(listPage);
      await refreshDashboard();
      setNotice("Purchase Order deleted.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to delete Purchase Order.");
    }
  }

  async function saveSupplier(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (editingSupplierId) await api.updateSupplier(editingSupplierId, supplierForm);
      else await api.createSupplier(supplierForm);
      setSupplierForm({ ...EMPTY_SUPPLIER });
      setEditingSupplierId(null);
      await refreshSuppliers("");
      setNotice("Supplier saved.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save supplier.");
    } finally {
      setBusy(false);
    }
  }

  async function changeSupplierActive(supplier: Supplier) {
    try {
      await api.setSupplierActive(supplier.id, !supplier.isActive);
      await refreshSuppliers("");
      setNotice(supplier.isActive ? "Supplier deactivated." : "Supplier activated.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to update supplier.");
    }
  }

  async function removeSupplier(supplier: Supplier) {
    if (!window.confirm(`Delete supplier "${supplier.companyName}"?`)) return;
    try {
      await api.deleteSupplier(supplier.id);
      await refreshSuppliers("");
      setNotice("Supplier deleted.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to delete supplier.");
    }
  }

  async function saveCompanySettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!settings || !admin) return;
    setSettingsSaving(true);
    setError("");
    try {
      const saved = await api.saveSettings(settings);
      setSettings(saved);
      setNotice("Purchase Order company settings saved.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save settings.");
    } finally {
      setSettingsSaving(false);
    }
  }

  async function restoreCompanySettings() {
    if (!admin || !window.confirm("Restore the original Purchase Order company defaults? Existing saved orders will remain unchanged.")) return;
    setSettingsSaving(true);
    setError("");
    try {
      const restored = await api.restoreSettings();
      setSettings(restored);
      setNotice("Original Purchase Order defaults restored.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to restore defaults.");
    } finally {
      setSettingsSaving(false);
    }
  }

  async function uploadAsset(purpose: AssetPurpose, event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !settings) return;
    setError("");
    try {
      const asset = await api.uploadAsset(file, purpose);
      const assetKey = purpose === "logo" ? "logoAssetId" : purpose === "seal" ? "sealAssetId" : "signatureAssetId";
      setSettings({
        ...settings,
        company: {
          ...settings.company,
          [assetKey]: asset.id,
          ...(purpose === "logo" ? { useDefaultLogo: false } : {}),
        },
      });
      setAssetPreviews((current) => ({ ...current, [asset.id]: asset.dataUrl }));
      setNotice(`${purpose} uploaded. Save settings to use it as the default.`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : `Unable to upload ${purpose}.`);
    }
  }

  function resetSupplierForm() {
    setSupplierForm({ ...EMPTY_SUPPLIER });
    setEditingSupplierId(null);
  }

  function applySupplier(supplier: Supplier) {
    if (!document) return;
    updateDocument((current) => ({
      ...current,
      supplierId: supplier.id,
      supplier: {
        companyName: supplier.companyName,
        contactPerson: supplier.contactPerson,
        gstin: supplier.gstin,
        includeGstin: true,
        address: supplier.address,
        city: supplier.city,
        state: supplier.state,
        postalCode: supplier.postalCode,
        country: supplier.country,
        email: supplier.email,
        phone: supplier.phone,
        notes: supplier.notes,
      },
    }));
  }

  const navItems: { key: ModuleSection | "home"; label: string; icon: typeof LayoutDashboard }[] = [
    { key: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { key: "builder", label: "Create Purchase Order", icon: FilePlus2 },
    { key: "saved", label: "Saved Purchase Orders", icon: FileText },
    { key: "suppliers", label: "Supplier Management", icon: Truck },
    { key: "terms", label: "Terms & Conditions", icon: FileText },
    { key: "settings", label: "Company Settings", icon: Settings },
    { key: "home", label: "Back to Home", icon: ArrowLeft },
  ];

  function navigateModule(key: ModuleSection | "home") {
    if (key === "home") {
      onBackToHome();
      return;
    }
    if (key === "builder") {
      if (!document) startNewOrder();
      else setSection("builder");
      return;
    }
    setSection(key);
    setError("");
    setNotice("");
    if (key === "dashboard") void refreshDashboard();
    if (key === "suppliers") void refreshSuppliers("");
    if (key === "saved") {
      setListPage(1);
      void loadOrders(1);
    }
    if (key === "terms" || key === "settings") {
      if (settings) return;
      void loadSettings();
    }
  }

  const companyEditor = (
    company: CompanySettings["company"],
    onChange: (field: keyof CompanySettings["company"], value: string | number | boolean | null) => void,
    disabled: boolean,
  ) => (
    <div className="po-form-grid">
      <Field label="Company Legal Name" value={company.legalName} disabled={disabled} onChange={(value) => onChange("legalName", value)} />
      <Field label="Company Display Name" value={company.displayName} disabled={disabled} onChange={(value) => onChange("displayName", value)} />
      <Field label="GSTIN" value={company.gstin} disabled={disabled} onChange={(value) => onChange("gstin", value)} />
      <Field label="CIN" value={company.cin} disabled={disabled} onChange={(value) => onChange("cin", value)} />
      <Field label="Footer Company Name" value={company.footerName} disabled={disabled} onChange={(value) => onChange("footerName", value)} />
      <Field label="Company Address" value={company.address} multiline rows={4} disabled={disabled} onChange={(value) => onChange("address", value)} />
      <Field label="Footer Address" value={company.footerAddress} multiline rows={3} disabled={disabled} onChange={(value) => onChange("footerAddress", value)} />
    </div>
  );

  const settingsAssetSlots: { purpose: AssetPurpose; key: "logoAssetId" | "sealAssetId" | "signatureAssetId"; label: string }[] = [
    { purpose: "logo", key: "logoAssetId", label: "Company Logo" },
    { purpose: "seal", key: "sealAssetId", label: "Company Seal" },
    { purpose: "signature", key: "signatureAssetId", label: "Authorized Signature" },
  ];

  const termsEditor = (terms: TermItem[], onChange: (terms: TermItem[]) => void, disabled: boolean, onRestore?: () => void) => (
    <TermsEditor terms={terms} onChange={onChange} disabled={disabled} onRestore={onRestore} />
  );

  let content: ReactNode;

  if (section === "dashboard") {
    content = (
      <>
        <div className="po-page-heading">
          <div><p className="po-eyebrow">OVERVIEW</p><h1>Purchase Order Dashboard</h1><p>Purchase Order statistics for your authorized records.</p></div>
          <button type="button" className="po-button primary" onClick={startNewOrder}><Plus size={17} /> New Purchase Order</button>
        </div>
        <div className="po-stat-grid">
          <Stat label="Total Purchase Orders" value={dashboard?.total ?? (dashboardLoading ? "…" : "—")} />
          <Stat label="Draft Purchase Orders" value={dashboard?.drafts ?? (dashboardLoading ? "…" : "—")} />
          <Stat label="Completed Purchase Orders" value={dashboard?.completed ?? (dashboardLoading ? "…" : "—")} />
          <Stat label="Purchase Value" value={dashboard ? `₹ ${formatMoney(dashboard.purchaseValue)}` : dashboardLoading ? "…" : "—"} />
        </div>
        <section className="po-panel">
          <div className="po-panel-heading"><h2>Recent Purchase Orders</h2><button className="po-button secondary" type="button" onClick={() => void refreshDashboard()}><RefreshCw size={15} /> Refresh</button></div>
          {dashboardLoading ? <div className="po-inline-loading"><LoaderCircle className="po-spin" size={20} /> Loading dashboard…</div> : dashboardError ? (
            <EmptyState title="Dashboard data unavailable" body={dashboardError} action={<button className="po-button secondary" type="button" onClick={() => void refreshDashboard()}><RefreshCw size={15} /> Retry</button>} />
          ) : dashboard?.recent.length ? (
            <OrderTable
              rows={dashboard.recent}
              busy={busy}
              onOpen={(id) => void openOrder(id)}
              onPreview={(id) => void previewSavedOrder(id)}
              onDownload={(row) => void downloadOrder(row.id, row.purchaseOrderNumber)}
              onDuplicate={(id) => void duplicateOrder(id)}
              onDelete={(id) => void removeOrder(id)}
            />
          ) : dashboard ? <EmptyState title="No purchase orders yet" body="Create a draft to begin. No sample purchase orders are inserted." /> : <EmptyState title="Dashboard data unavailable" body="Dashboard data has not been loaded." action={<button className="po-button secondary" type="button" onClick={() => void refreshDashboard()}><RefreshCw size={15} /> Retry</button>} />}
        </section>
      </>
    );
  } else if (section === "builder") {
    content = document ? (
      <>
        <div className="po-page-heading">
          <div><p className="po-eyebrow">{orderId ? `PURCHASE ORDER #${orderId}` : "NEW DOCUMENT"}</p><h1>{orderId ? "Edit Purchase Order" : "Create Purchase Order"}</h1><p>{savingStatus}</p></div>
          <div className="po-toolbar">
            <button className="po-button secondary" type="button" onClick={() => void previewDocument(document)}><Eye size={16} /> Preview PDF</button>
            {orderId && <button className="po-button secondary" type="button" onClick={() => void downloadOrder(orderId, document.purchaseOrderNumber)}><Download size={16} /> Download PDF</button>}
          </div>
        </div>
        <div className="po-stepper" aria-label="Purchase Order pages">
          {PAGE_TITLES.map((title, index) => (
            <button type="button" key={title} className={page === index ? "active" : page > index ? "complete" : ""} onClick={() => setPage(index)}>
              <span>{String(index + 1).padStart(2, "0")}</span>{title}
            </button>
          ))}
          <strong>Page {String(page + 1).padStart(2, "0")} of 03</strong>
        </div>

        {page === 0 ? (
          <section className="po-panel po-builder-panel">
            <div className="po-panel-heading"><h2>Purchase Order Details</h2><span className="po-status">{orderStatus}</span></div>
            <div className="po-brand-row">
              {settingsAssetSlots.map((asset) => {
                const id = document.company[asset.key];
                return (
                  <div className="po-brand-chip" key={asset.purpose}>
                    {id && assetPreviews[id] ? <img src={assetPreviews[id]} alt={asset.label} /> : asset.purpose === "logo" && document.company.useDefaultLogo ? <img src={defaultLogoUrl} alt="AlphaNumeric logo" /> : <span className="po-brand-placeholder"><FileText size={18} /></span>}
                    <span>{asset.label}{id ? " available" : " not uploaded"}</span>
                  </div>
                );
              })}
              {admin && <button className="po-button secondary" type="button" onClick={() => setSection("settings")}><Settings size={15} /> Manage branding</button>}
            </div>
            <h3>Purchase Order Information</h3>
            <div className="po-form-grid">
              <Field label="Purchase Order Number" value={document.purchaseOrderNumber} onChange={(value) => updateDocument((current) => ({ ...current, purchaseOrderNumber: value }))} />
              <Field label="Purchase Order Date" type="date" value={document.purchaseOrderDate} onChange={(value) => updateDocument((current) => ({ ...current, purchaseOrderDate: value }))} />
              <Field label="Salutation" value={document.salutation} onChange={(value) => updateDocument((current) => ({ ...current, salutation: value }))} />
              <Field label="Subject" value={document.subject} onChange={(value) => updateDocument((current) => ({ ...current, subject: value }))} />
              <Field label="Reference" value={document.reference} onChange={(value) => updateDocument((current) => ({ ...current, reference: value }))} />
              <Field label="Introduction Paragraph" value={document.introduction} multiline rows={3} onChange={(value) => updateDocument((current) => ({ ...current, introduction: value }))} />
            </div>
            <h3>From Company Details</h3>
            {companyEditor(document.company, (field, value) => updateDocument((current) => ({ ...current, company: { ...current.company, [field]: value } as PurchaseOrderDocument["company"] })), false)}
            <div className="po-form-grid po-brand-permissions">
              <label className="po-check-label"><input type="checkbox" checked={document.company.useDefaultLogo} onChange={(event) => updateDocument((current) => ({ ...current, company: { ...current.company, useDefaultLogo: event.target.checked } }))} /> Use the approved AlphaNumeric logo</label>
              <label className="po-check-label"><input type="checkbox" disabled={!admin} checked={document.company.includeSeal} onChange={(event) => updateDocument((current) => ({ ...current, company: { ...current.company, includeSeal: event.target.checked } }))} /> Include approved company seal in PDF</label>
              <label className="po-check-label"><input type="checkbox" disabled={!admin} checked={document.company.includeSignature} onChange={(event) => updateDocument((current) => ({ ...current, company: { ...current.company, includeSignature: event.target.checked } }))} /> Include approved authorized signature in PDF</label>
            </div>
            <h3>To Supplier Details</h3>
            <div className="po-form-grid po-supplier-pick">
              <label className="po-field"><span>Select saved supplier</span>
                <select value={document.supplierId ?? ""} onChange={(event) => {
                  const supplier = suppliers.find((item) => item.id === Number(event.target.value));
                  if (supplier) applySupplier(supplier);
                  else updateDocument((current) => ({ ...current, supplierId: null }));
                }}>
                  <option value="">Enter supplier manually</option>
                  {suppliers.filter((supplier) => supplier.isActive).map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.companyName}</option>)}
                </select>
              </label>
              <Field label="Supplier Company Name" value={document.supplier.companyName} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, companyName: value } }))} />
              <Field label="Contact Person" value={document.supplier.contactPerson} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, contactPerson: value } }))} />
              <Field label="GSTIN" value={document.supplier.gstin} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, gstin: value } }))} />
              <Field label="Address" value={document.supplier.address} multiline rows={3} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, address: value } }))} />
              <Field label="City" value={document.supplier.city} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, city: value } }))} />
              <Field label="State" value={document.supplier.state} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, state: value } }))} />
              <Field label="Postal Code" value={document.supplier.postalCode} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, postalCode: value } }))} />
              <Field label="Country" value={document.supplier.country} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, country: value } }))} />
              <Field label="Email" type="email" value={document.supplier.email} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, email: value } }))} />
              <Field label="Phone" value={document.supplier.phone} onChange={(value) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, phone: value } }))} />
              <label className="po-check-label po-print-check"><input type="checkbox" checked={document.supplier.includeGstin} onChange={(event) => updateDocument((current) => ({ ...current, supplier: { ...current.supplier, includeGstin: event.target.checked } }))} /> Print supplier GSTIN when provided</label>
            </div>
            <h3>Closing Paragraphs</h3>
            <div className="po-form-grid">
              {document.closingParagraphs.map((closing, index) => (
                <Field key={index} label={`Closing Paragraph ${index + 1}`} value={closing} multiline rows={4} onChange={(value) => updateDocument((current) => ({ ...current, closingParagraphs: current.closingParagraphs.map((item, position) => position === index ? value : item) }))} />
              ))}
            </div>
            <div className="po-button-row">
              <button type="button" className="po-button secondary" onClick={() => {
                if (!window.confirm("Clear the current editor and start a fresh draft? Any saved Purchase Order will remain unchanged.")) return;
                startNewOrder();
              }}><X size={16} /> Clear All</button>
              <button type="button" className="po-button secondary" onClick={() => setPage(1)}>Next Page <ChevronRight size={16} /></button>
            </div>
          </section>
        ) : page === 1 ? (
          <section className="po-panel po-builder-panel">
            <div className="po-panel-heading"><div><h2>Material Details</h2><p>Financial values use decimal arithmetic; totals are recalculated by the backend.</p></div>
              <button type="button" className="po-button primary" disabled={document.materials.length >= 500} onClick={() => updateDocument((current) => ({ ...current, materials: [...current.materials, { id: makeId(), description: "", unit: "Nos", quantity: "0", unitRate: "0.00", manualAmountOverride: null }] }))}><Plus size={16} /> Add material</button>
            </div>
            {document.materials.length >= 500 && <p className="po-warning">The maximum of 500 material rows has been reached.</p>}
            <datalist id="po-unit-options">{UNIT_OPTIONS.map((unit) => <option key={unit} value={unit} />)}</datalist>
            <div className="po-table-wrap">
              <table className="po-material-table">
                <thead><tr><th>S. No.</th><th>Material Description</th><th>Units</th><th>Qty</th><th>Unit Rate (in Rs)</th><th>Amount (in Rs)</th></tr></thead>
                <tbody>
                  {document.materials.map((item, index) => {
                    const calculated = decimalProduct(item.quantity, item.unitRate);
                    const effective = effectiveAmount(item);
                    return (
                      <tr key={item.id}>
                        <td><div className="po-row-actions"><span>{index + 1}</span><button type="button" title="Move up" aria-label="Move material up" disabled={index === 0} onClick={() => updateDocument((current) => {
                          const rows = [...current.materials]; [rows[index - 1], rows[index]] = [rows[index], rows[index - 1]]; return { ...current, materials: rows };
                        })}><ArrowUp size={14} /></button><button type="button" title="Move down" aria-label="Move material down" disabled={index === document.materials.length - 1} onClick={() => updateDocument((current) => {
                          const rows = [...current.materials]; [rows[index + 1], rows[index]] = [rows[index], rows[index + 1]]; return { ...current, materials: rows };
                        })}><ArrowDown size={14} /></button><button type="button" title="Delete material" aria-label="Delete material" onClick={() => updateDocument((current) => ({ ...current, materials: current.materials.filter((row) => row.id !== item.id) }))}><Trash2 size={14} /></button></div></td>
                        <td><textarea aria-label={`Material ${index + 1} description`} value={item.description} rows={3} onChange={(event) => updateDocument((current) => ({ ...current, materials: current.materials.map((row) => row.id === item.id ? { ...row, description: event.target.value } : row) }))} /></td>
                        <td><input aria-label={`Material ${index + 1} unit`} list="po-unit-options" value={item.unit} onChange={(event) => updateDocument((current) => ({ ...current, materials: current.materials.map((row) => row.id === item.id ? { ...row, unit: event.target.value } : row) }))} /></td>
                        <td><input aria-label={`Material ${index + 1} quantity`} type="number" min="0" step="0.001" value={item.quantity} onChange={(event) => updateDocument((current) => ({ ...current, materials: current.materials.map((row) => row.id === item.id ? { ...row, quantity: event.target.value } : row) }))} /></td>
                        <td><input aria-label={`Material ${index + 1} unit rate`} type="number" min="0" step="0.01" value={item.unitRate} onChange={(event) => updateDocument((current) => ({ ...current, materials: current.materials.map((row) => row.id === item.id ? { ...row, unitRate: event.target.value } : row) }))} /></td>
                        <td><div className="po-amount-cell"><strong>₹ {formatMoney(effective.toFixed(2))}</strong><label className="po-check-label"><input type="checkbox" checked={item.manualAmountOverride !== null} onChange={(event) => updateDocument((current) => ({ ...current, materials: current.materials.map((row) => row.id === item.id ? { ...row, manualAmountOverride: event.target.checked ? calculated.toFixed(2) : null } : row) }))} /> Override</label>{item.manualAmountOverride !== null && <><input aria-label={`Material ${index + 1} manual amount override`} type="number" min="0" step="0.01" value={item.manualAmountOverride} onChange={(event) => updateDocument((current) => ({ ...current, materials: current.materials.map((row) => row.id === item.id ? { ...row, manualAmountOverride: event.target.value } : row) }))} /><button type="button" className="po-text-button" onClick={() => updateDocument((current) => ({ ...current, materials: current.materials.map((row) => row.id === item.id ? { ...row, manualAmountOverride: null } : row) }))}>Reset override</button></>}</div></td>
                      </tr>
                    );
                  })}
                  {!document.materials.length && <tr><td className="po-empty-cell" colSpan={6}>No material rows yet. Add a row when you are ready.</td></tr>}
                </tbody>
                <tfoot><tr><th colSpan={5}>Total Amount (in Rs)</th><th>₹ {formatMoney(document.materials.reduce((sum, item) => sum.plus(effectiveAmount(item)), new Decimal(0)).toFixed(2))}</th></tr></tfoot>
              </table>
            </div>
            <div className="po-button-row">
              <button type="button" className="po-button secondary" onClick={() => setPage(0)}><ChevronLeft size={16} /> Previous Page</button>
              <button type="button" className="po-button secondary" onClick={() => setPage(2)}>Next Page <ChevronRight size={16} /></button>
            </div>
          </section>
        ) : (
          <section className="po-panel po-builder-panel">
            <div className="po-panel-heading"><div><h2>Terms &amp; Conditions</h2><p>Select and edit clauses for this Purchase Order. Selected terms are renumbered in the PDF.</p></div></div>
            <div className="po-review-box">
              <strong>Contractual review notice</strong>
              <p>These clauses were transcribed from an older scanned document and require authorized review before issue. Source wording and cross-references have not been silently changed.</p>
              <ul>{TERM_WARNINGS.map((warning) => <li key={warning}>{warning}</li>)}</ul>
            </div>
            {termsEditor(document.terms, (terms) => updateDocument((current) => ({ ...current, terms })), false, () => {
              if (!defaultSettings || !window.confirm("Replace this order's customized terms with the current company defaults?")) return;
              updateDocument((current) => ({ ...current, terms: defaultSettings.terms.map((term) => ({ ...term })) }));
            })}
            <label className="po-review-confirm"><input type="checkbox" checked={document.projectTermsReviewed} onChange={(event) => updateDocument((current) => ({ ...current, projectTermsReviewed: event.target.checked }))} /> I have reviewed the project-specific contractual terms, dates, supplier details, and commercial conditions.</label>
            <div className="po-button-row">
              <button type="button" className="po-button secondary" onClick={() => setPage(1)}><ChevronLeft size={16} /> Previous Page</button>
              <button type="button" className="po-button secondary" onClick={() => void previewDocument(document)}><Eye size={16} /> Preview PDF</button>
            </div>
          </section>
        )}
        <div className="po-builder-footer">
          <span className={`po-save-status ${savingStatus.startsWith("Autosave failed") ? "error" : ""}`}>{savingStatus}</span>
          <div className="po-button-row">
            <button type="button" className="po-button secondary" disabled={busy} onClick={() => void saveOrder("DRAFT")}><Save size={16} /> Save Draft</button>
            <button type="button" className="po-button primary" disabled={busy} onClick={() => void saveOrder("ISSUED")}><Check size={16} /> {orderId && orderStatus !== "DRAFT" ? "Update Purchase Order" : "Save Purchase Order"}</button>
            {orderId && orderStatus === "ISSUED" && <button type="button" className="po-button secondary" disabled={busy} onClick={() => void saveOrder("COMPLETED")}><Check size={16} /> Mark Completed</button>}
          </div>
        </div>
      </>
    ) : <EmptyState title="No Purchase Order is open" body="Create a new Purchase Order or open one from Saved Purchase Orders." action={<button className="po-button primary" type="button" onClick={startNewOrder}><Plus size={16} /> New Purchase Order</button>} />;
  } else if (section === "saved") {
    content = (
      <>
        <div className="po-page-heading"><div><p className="po-eyebrow">DOCUMENTS</p><h1>Saved Purchase Orders</h1><p>Search, filter, edit, preview, download, duplicate, or delete your authorized records.</p></div><button className="po-button primary" type="button" onClick={startNewOrder}><Plus size={16} /> New Purchase Order</button></div>
        <section className="po-panel">
          <div className="po-filter-row">
            <label className="po-search"><Search size={16} /><input placeholder="Search number, supplier, or subject" value={orderSearch} onChange={(event) => { setOrderSearch(event.target.value); setListPage(1); }} /></label>
            <select aria-label="Filter by status" value={statusFilter} onChange={(event) => { setStatusFilter(event.target.value as OrderStatus | ""); setListPage(1); }}><option value="">All statuses</option><option value="DRAFT">Draft</option><option value="ISSUED">Issued</option><option value="COMPLETED">Completed</option></select>
            <label className="po-date-filter">From <input type="date" value={fromDate} onChange={(event) => { setFromDate(event.target.value); setListPage(1); }} /></label>
            <label className="po-date-filter">To <input type="date" value={toDate} onChange={(event) => { setToDate(event.target.value); setListPage(1); }} /></label>
            <button className="po-button secondary" type="button" onClick={() => void loadOrders(listPage)}><RefreshCw size={15} /> Refresh</button>
          </div>
          {listLoading ? <div className="po-inline-loading"><LoaderCircle className="po-spin" size={20} /> Loading saved Purchase Orders…</div> : orders ? orders.items.length ? (
            <>
              <OrderTable rows={orders.items} busy={busy} onOpen={(id) => void openOrder(id)} onPreview={(id) => void previewSavedOrder(id)} onDownload={(row) => void downloadOrder(row.id, row.purchaseOrderNumber)} onDuplicate={(id) => void duplicateOrder(id)} onDelete={(id) => void removeOrder(id)} />
              <div className="po-pagination"><span>{orders.total} Purchase Orders</span><div><button className="po-button secondary" type="button" disabled={listPage <= 1} onClick={() => setListPage((value) => Math.max(1, value - 1))}>Previous</button><span>Page {listPage} of {Math.max(1, Math.ceil(orders.total / orders.pageSize))}</span><button className="po-button secondary" type="button" disabled={listPage >= Math.ceil(orders.total / orders.pageSize)} onClick={() => setListPage((value) => value + 1)}>Next</button></div></div>
            </>
          ) : <EmptyState title="No saved Purchase Orders" body="No records match the current search and filters." /> : <EmptyState title="Saved Purchase Orders unavailable" body={ordersError || "The API request failed; saved data has not been assumed empty."} action={<button className="po-button secondary" type="button" onClick={() => void loadOrders(listPage)}><RefreshCw size={15} /> Retry</button>} />}
        </section>
      </>
    );
  } else if (section === "suppliers") {
    content = (
      <>
        <div className="po-page-heading"><div><p className="po-eyebrow">CONTACTS</p><h1>Supplier Management</h1><p>Supplier records are module-specific. Saved orders preserve their own supplier snapshots.</p></div></div>
        <div className="po-two-column">
          <section className="po-panel">
            <div className="po-panel-heading"><h2>{editingSupplierId ? "Edit Supplier" : "Add Supplier"}</h2></div>
            <form onSubmit={(event) => void saveSupplier(event)}>
              <SupplierFields value={supplierForm} onChange={setSupplierForm} />
              <div className="po-button-row"><button type="submit" className="po-button primary" disabled={busy}><Save size={16} /> {editingSupplierId ? "Update Supplier" : "Save Supplier"}</button><button type="button" className="po-button secondary" onClick={resetSupplierForm}>Clear</button></div>
            </form>
          </section>
          <section className="po-panel">
            <div className="po-panel-heading"><h2>Saved Suppliers</h2><button className="po-button secondary" type="button" onClick={() => void refreshSuppliers("")}><RefreshCw size={15} /> Refresh</button></div>
            <label className="po-search"><Search size={16} /><input placeholder="Search suppliers" value={supplierSearch} onChange={(event) => { setSupplierSearch(event.target.value); void refreshSuppliers(event.target.value); }} /></label>
            <div className="po-supplier-list">
              {supplierLoading ? <div className="po-inline-loading"><LoaderCircle className="po-spin" size={20} /> Loading suppliers…</div> : supplierError ? <EmptyState title="Suppliers unavailable" body={supplierError} action={<button className="po-button secondary" type="button" onClick={() => void refreshSuppliers(supplierSearch)}><RefreshCw size={15} /> Retry</button>} /> : suppliers.map((supplier) => (
                <article className="po-supplier-card" key={supplier.id}>
                  <div><strong>{supplier.companyName}</strong><span>{[supplier.city, supplier.state].filter(Boolean).join(", ") || "Address not provided"}</span><span>{supplier.gstin || "GSTIN not provided"} · {supplier.isActive ? "Active" : "Inactive"}</span></div>
                  <div className="po-mini-actions">
                    <button type="button" title="Edit supplier" onClick={() => { setEditingSupplierId(supplier.id); setSupplierForm({ companyName: supplier.companyName, contactPerson: supplier.contactPerson, gstin: supplier.gstin, includeGstin: true, address: supplier.address, city: supplier.city, state: supplier.state, postalCode: supplier.postalCode, country: supplier.country, email: supplier.email, phone: supplier.phone, notes: supplier.notes }); }}><Settings size={15} /></button>
                    <button type="button" title={supplier.isActive ? "Deactivate supplier" : "Activate supplier"} onClick={() => void changeSupplierActive(supplier)}><X size={15} /></button>
                    <button type="button" title="Delete supplier" onClick={() => void removeSupplier(supplier)}><Trash2 size={15} /></button>
                  </div>
                </article>
              ))}
              {!supplierLoading && !supplierError && !suppliers.length && <p className="po-muted">No suppliers found.</p>}
            </div>
          </section>
        </div>
      </>
    );
  } else if (section === "settings" || section === "terms") {
    content = settings ? (
      <>
        {settingsError && <div className="po-alert error" role="alert">{settingsError}</div>}
        <div className="po-page-heading"><div><p className="po-eyebrow">MODULE DEFAULTS</p><h1>{section === "terms" ? "Terms & Conditions" : "Company Settings"}</h1><p>{admin ? "Changes affect new documents only. Saved Purchase Orders retain their snapshots." : "Company defaults are view-only; ask an administrator to make changes."}</p></div>
          {section === "settings" && admin && <button type="button" className="po-button secondary" disabled={settingsSaving} onClick={() => void restoreCompanySettings()}><RefreshCw size={15} /> Restore Original Defaults</button>}
        </div>
        <form className="po-panel po-settings-form" onSubmit={(event) => void saveCompanySettings(event)}>
          {section === "settings" && <>
            <div className="po-panel-heading"><h2>Company Details</h2></div>
            {companyEditor(settings.company, (field, value) => setSettings((current) => current ? { ...current, company: { ...current.company, [field]: value } as CompanySettings["company"] } : current), !admin)}
            <div className="po-form-grid po-brand-permissions">
              <label className="po-check-label"><input type="checkbox" disabled={!admin} checked={settings.company.includeSeal} onChange={(event) => setSettings((current) => current ? { ...current, company: { ...current.company, includeSeal: event.target.checked } } : current)} /> Include the approved company seal by default</label>
              <label className="po-check-label"><input type="checkbox" disabled={!admin} checked={settings.company.includeSignature} onChange={(event) => setSettings((current) => current ? { ...current, company: { ...current.company, includeSignature: event.target.checked } } : current)} /> Include the approved authorized signature by default</label>
            </div>
            <div className="po-asset-grid">
              {settingsAssetSlots.map((asset) => {
                const id = settings.company[asset.key];
                return (
                  <div className="po-asset-card" key={asset.purpose}>
                    <strong>{asset.label}</strong>
                    {id && assetPreviews[id] ? <img src={assetPreviews[id]} alt={`${asset.label} preview`} /> : asset.purpose === "logo" && settings.company.useDefaultLogo ? <img src={defaultLogoUrl} alt="AlphaNumeric logo preview" /> : <span className="po-asset-empty">No approved image uploaded</span>}
                    {admin && <div className="po-toolbar">
                      <label className="po-button secondary po-upload-button"><Upload size={15} /> {id ? "Replace" : "Upload"}<input type="file" accept="image/png,image/jpeg,image/webp" onChange={(event) => void uploadAsset(asset.purpose, event)} /></label>
                      {id && <button type="button" className="po-button secondary" onClick={() => setSettings((current) => current ? { ...current, company: { ...current.company, [asset.key]: null, ...(asset.purpose === "logo" ? { useDefaultLogo: false } : {}) } } : current)}>Remove</button>}
                      {asset.purpose === "logo" && <label className="po-check-label"><input type="checkbox" checked={settings.company.useDefaultLogo} onChange={(event) => setSettings((current) => current ? { ...current, company: { ...current.company, useDefaultLogo: event.target.checked } } : current)} /> Use approved default logo</label>}
                    </div>}
                  </div>
                );
              })}
            </div>
            <div className="po-form-grid">
              <Field label="Default Salutation" value={settings.defaultSalutation} disabled={!admin} onChange={(value) => setSettings((current) => current ? { ...current, defaultSalutation: value } : current)} />
              <Field label="Default Introduction" value={settings.defaultIntroduction} multiline rows={4} disabled={!admin} onChange={(value) => setSettings((current) => current ? { ...current, defaultIntroduction: value } : current)} />
              {settings.closingParagraphs.map((closing, index) => <Field key={index} label={`Default Closing Paragraph ${index + 1}`} value={closing} multiline rows={4} disabled={!admin} onChange={(value) => setSettings((current) => current ? { ...current, closingParagraphs: current.closingParagraphs.map((item, position) => index === position ? value : item) } : current)} />)}
            </div>
          </>}
          {section === "terms" && <div className="po-panel-heading"><h2>Default Terms &amp; Conditions</h2></div>}
          {termsEditor(settings.terms, (terms) => setSettings((current) => current ? { ...current, terms } : current), !admin, admin ? () => {
            if (!defaultSettings || !window.confirm("Replace customized company terms with the original 20 default clauses?")) return;
            setSettings((current) => current && defaultSettings ? { ...current, terms: defaultSettings.terms.map((term) => ({ ...term })) } : current);
          } : undefined)}
          {admin && <div className="po-button-row po-settings-save"><button type="submit" className="po-button primary" disabled={settingsSaving}><Save size={16} /> Save Settings</button></div>}
        </form>
      </>
    ) : <EmptyState title={settingsLoading ? "Loading settings" : "Settings unavailable"} body={settingsError || (settingsLoading ? "Loading company settings and contractual terms…" : "Unable to load Purchase Order settings.")} action={!settingsLoading ? <button className="po-button secondary" type="button" onClick={() => void loadSettings()}><RefreshCw size={15} /> Retry</button> : undefined} />;
  }

  return (
    <div className="po-shell">
      <aside className="po-sidebar">
        <div className="po-brand"><span className="po-brand-icon"><ShoppingCart size={21} /></span><span><strong>Purchase-Order</strong><small>AlphaNumeric</small></span></div>
        <nav className="po-nav" aria-label="Purchase Order navigation">
          {navItems.map(({ key, label, icon: Icon }) => (
            <button type="button" key={key} className={`po-nav-item ${key === section ? "active" : ""}`} onClick={() => navigateModule(key)}>
              <Icon size={18} /><span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="po-user"><span>{user.full_name}</span><small>{admin ? "Administrator" : "Employee"}</small></div>
      </aside>
      <main className="po-main">
        {(error || notice) && <div className={`po-alert ${error ? "error" : "success"}`} role={error ? "alert" : "status"}>{error || notice}<button type="button" aria-label="Dismiss message" onClick={() => { setError(""); setNotice(""); }}><X size={16} /></button></div>}
        {content}
      </main>
    </div>
  );

}

function Field({
  label,
  value,
  onChange,
  type = "text",
  multiline = false,
  rows = 3,
  disabled = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  multiline?: boolean;
  rows?: number;
  disabled?: boolean;
}) {
  return (
    <label className="po-field">
      <span>{label}</span>
      {multiline
        ? <textarea rows={rows} value={value} disabled={disabled} onChange={(event) => onChange(event.target.value)} />
        : <input type={type} value={value} disabled={disabled} onChange={(event) => onChange(event.target.value)} />}
    </label>
  );
}

function SupplierFields({
  value,
  onChange,
}: {
  value: SupplierSnapshot;
  onChange: (value: SupplierSnapshot) => void;
}) {
  const field = (key: Exclude<keyof SupplierSnapshot, "includeGstin">) => (next: string) => onChange({ ...value, [key]: next });
  return (
    <div className="po-form-grid">
      <Field label="Company Name" value={value.companyName} onChange={field("companyName")} />
      <Field label="Contact Person" value={value.contactPerson} onChange={field("contactPerson")} />
      <Field label="GSTIN" value={value.gstin} onChange={field("gstin")} />
      <Field label="Email" type="email" value={value.email} onChange={field("email")} />
      <Field label="Phone" value={value.phone} onChange={field("phone")} />
      <Field label="Country" value={value.country} onChange={field("country")} />
      <Field label="Address" value={value.address} multiline rows={3} onChange={field("address")} />
      <Field label="City" value={value.city} onChange={field("city")} />
      <Field label="State" value={value.state} onChange={field("state")} />
      <Field label="Postal Code" value={value.postalCode} onChange={field("postalCode")} />
      <Field label="Notes" value={value.notes} multiline rows={3} onChange={field("notes")} />
    </div>
  );
}

function Stat({ label, value }: { label: string; value: ReactNode }) {
  return <article className="po-stat"><span>{label}</span><strong>{value}</strong></article>;
}

function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return <div className="po-empty"><FileText size={28} /><strong>{title}</strong><p>{body}</p>{action}</div>;
}

function OrderTable({
  rows,
  busy,
  onOpen,
  onPreview,
  onDownload,
  onDuplicate,
  onDelete,
}: {
  rows: PurchaseOrderListResponse["items"] | DashboardResponse["recent"];
  busy: boolean;
  onOpen: (id: number) => void;
  onPreview: (id: number) => void;
  onDownload: (row: PurchaseOrderListResponse["items"][number]) => void;
  onDuplicate: (id: number) => void;
  onDelete: (id: number) => void;
}) {
  return (
    <div className="po-table-wrap">
      <table className="po-order-table">
        <thead><tr><th>Purchase Order Number</th><th>Supplier</th><th>Subject</th><th>Date</th><th>Created By</th><th>Total Amount</th><th>Status</th><th>Last Updated</th><th>Actions</th></tr></thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td><strong>{row.purchaseOrderNumber || "Draft"}</strong></td>
              <td>{row.supplierName || "—"}</td>
              <td>{row.subject || "—"}</td>
              <td>{row.purchaseOrderDate}</td>
              <td>{row.createdBy}</td>
              <td>₹ {formatMoney(row.totalAmount)}</td>
              <td><span className={`po-status status-${row.status.toLowerCase()}`}>{row.status}</span></td>
              <td>{new Date(row.updatedAt).toLocaleString()}</td>
              <td><div className="po-row-actions">
                <button type="button" aria-label="Open or edit Purchase Order" title="Open/Edit" disabled={busy} onClick={() => onOpen(row.id)}><Settings size={15} /></button>
                <button type="button" aria-label="Preview PDF" title="Preview PDF" onClick={() => onPreview(row.id)}><Eye size={15} /></button>
                <button type="button" aria-label="Download PDF" title="Download PDF" onClick={() => onDownload(row)}><Download size={15} /></button>
                <button type="button" aria-label="Duplicate Purchase Order" title="Duplicate" disabled={busy} onClick={() => onDuplicate(row.id)}><Copy size={15} /></button>
                <button type="button" aria-label="Delete Purchase Order" title="Delete" onClick={() => onDelete(row.id)}><Trash2 size={15} /></button>
              </div></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
