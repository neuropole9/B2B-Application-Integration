export type OrderStatus = "DRAFT" | "ISSUED" | "COMPLETED";
export type AssetPurpose = "logo" | "seal" | "signature";

export type User = {
  id: number;
  clerk_user_id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
};

export type CompanySnapshot = {
  legalName: string;
  displayName: string;
  address: string;
  gstin: string;
  cin: string;
  footerName: string;
  footerAddress: string;
  logoAssetId: number | null;
  useDefaultLogo: boolean;
  sealAssetId: number | null;
  signatureAssetId: number | null;
  includeSeal: boolean;
  includeSignature: boolean;
};

export type SupplierSnapshot = {
  companyName: string;
  contactPerson: string;
  gstin: string;
  includeGstin: boolean;
  address: string;
  city: string;
  state: string;
  postalCode: string;
  country: string;
  email: string;
  phone: string;
  notes: string;
};

export type MaterialItem = {
  id: string;
  description: string;
  unit: string;
  quantity: string;
  unitRate: string;
  manualAmountOverride: string | null;
};

export type TermItem = {
  id: string;
  title: string;
  description: string;
  selected: boolean;
};

export type PurchaseOrderDocument = {
  purchaseOrderNumber: string;
  purchaseOrderDate: string;
  salutation: string;
  subject: string;
  reference: string;
  introduction: string;
  company: CompanySnapshot;
  supplier: SupplierSnapshot;
  supplierId: number | null;
  closingParagraphs: string[];
  materials: MaterialItem[];
  terms: TermItem[];
  projectTermsReviewed: boolean;
};

export type CompanySettings = {
  company: CompanySnapshot;
  defaultSalutation: string;
  defaultIntroduction: string;
  closingParagraphs: string[];
  terms: TermItem[];
};

export type PurchaseOrderSummary = {
  id: number;
  purchaseOrderNumber: string;
  purchaseOrderDate: string;
  supplierName: string;
  subject: string;
  totalAmount: string;
  status: OrderStatus;
  createdBy: string;
  createdAt: string;
  updatedAt: string;
};

export type PurchaseOrderResponse = PurchaseOrderSummary & {
  document: PurchaseOrderDocument;
};

export type PurchaseOrderListResponse = {
  items: PurchaseOrderSummary[];
  total: number;
  page: number;
  pageSize: number;
};

export type DashboardResponse = {
  total: number;
  drafts: number;
  completed: number;
  purchaseValue: string;
  recent: PurchaseOrderSummary[];
};

export type Supplier = SupplierSnapshot & {
  id: number;
  isActive: boolean;
  createdBy: string;
  createdAt: string;
  updatedAt: string;
};

export type AssetResponse = {
  id: number;
  purpose: AssetPurpose;
  contentType: string;
  dataUrl: string;
};
