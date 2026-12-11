export type QuoteStatus = "draft" | "issued" | "archived";
export type Role = "admin" | "staff";
export type ColumnType = "text" | "number" | "quantity" | "currency" | "amount";
export type CalculationRole = "serial" | "description" | "unit" | "quantity" | "rate" | "amount" | "none";
export type CellKind = "blank" | "priced" | "zero" | "included" | "client-scope";

export const DEFAULT_SIGNATURE_SELECTION = "default";

export interface CompanySettings {
  displayName: string;
  legalName: string;
  logoDataUrl?: string;
  address: string;
  website: string;
  email: string;
  phone: string;
  gstin?: string;
  currency: "INR" | "USD";
  quotePrefix: string;
  nextQuoteNumber: number;
  defaultTerms: string[];
  signatoryName: string;
  signatoryDesignation: string;
  signatureDataUrl?: string;
  timezone: string;
}

export interface Customer {
  id: string;
  companyName: string;
  contactPerson: string;
  address: string;
  email: string;
  phone: string;
  gstin?: string;
  archived: boolean;
  updatedAt: string;
}

export interface QuoteColumn {
  id: string;
  header: string;
  type: ColumnType;
  role: CalculationRole;
  width: number;
}

export interface QuoteCell {
  value: string;
  kind: CellKind;
}

export interface QuoteRow {
  id: string;
  cells: Record<string, QuoteCell>;
}

export interface TaxLine {
  label: string;
  ratePercent: string;
}

export interface FinancialConfig {
  allowUnpricedProposal: boolean;
  discountLabel: string;
  discountAmount: string;
  taxesEnabled: boolean;
  taxes: TaxLine[];
}

export interface EquipmentInfo {
  cabinetSize: string;
  cabinetQuantity: string;
  moduleSize: string;
  moduleDot: string;
  screenHeightMm: string;
  screenWidthMm: string;
  screenHeightFt: string;
  screenWidthFt: string;
}

export interface TechnicalEntry {
  id: string;
  category: string;
  label: string;
  value: string;
  unit?: string;
  secondLabel?: string;
  secondValue?: string;
  fullWidth?: boolean;
}

export interface EditableSection {
  id: string;
  title: string;
  enabled: boolean;
  order: number;
  body?: string;
  entries: string[];
  tableGroups?: SectionTableGroup[];
  kind?: "text" | "grouped" | "specifications" | "product-description" | "product-images";
  specGroups?: SpecGroup[];
}

export interface SpecPair {
  id: string;
  label: string;
  value: string;
}

export interface SpecRow {
  id: string;
  pairs: SpecPair[];
}

export interface SpecGroup {
  id: string;
  title: string;
  rows: SpecRow[];
}

export interface SectionTableGroup {
  id: string;
  title: string;
  rows: SectionTableRow[];
}

export interface SectionTableRow {
  id: string;
  label: string;
  description: string;
}

export interface ProductImage {
  id: string;
  caption: string;
  dataUrl: string;
}

export interface QuoteSnapshot {
  customer: Pick<Customer, "companyName" | "contactPerson" | "address" | "email" | "phone" | "gstin">;
  company: CompanySettings;
  issuedAt: string;
  totals: QuoteTotals;
}

export interface QuoteTotals {
  subtotal: string;
  discount: string;
  taxable: string;
  taxes: Array<{ label: string; amount: string }>;
  grandTotal: string;
  incompletePricing: string[];
}

export interface Quotation {
  id: string;
  status: QuoteStatus;
  quoteNumber: string;
  revision: number;
  date: string;
  customerId: string;
  customerSnapshot?: QuoteSnapshot["customer"];
  panel: string;
  projectType: string;
  currency: CompanySettings["currency"];
  projectName: string;
  siteLocation: string;
  subject: string;
  validity: string;
  referenceNumber: string;
  preparedBy: string;
  projectSummary: string;
  equipment: EquipmentInfo;
  columns: QuoteColumn[];
  rows: QuoteRow[];
  financialConfig: FinancialConfig;
  productDescription: string[];
  /** Legacy only: migrated into a normal editable section when old saved quotes are loaded. */
  technicalSpecs?: TechnicalEntry[];
  sections: EditableSection[];
  productImages: ProductImage[];
  signatureDataUrl?: string;
  closingStatement: string;
  snapshot?: QuoteSnapshot;
  parentQuoteId?: string;
  version: number;
  updatedAt: string;
}

export interface AppState {
  schemaVersion?: number;
  role: Role;
  signedIn: boolean;
  company: CompanySettings;
  customers: Customer[];
  quotations: Quotation[];
  ui: AppUiSettings;
}

export interface AppUiSettings {
  hiddenEditorPanels: string[];
}
