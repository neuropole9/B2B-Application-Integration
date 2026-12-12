
import {
  useMemo,
  useState,
  type ChangeEvent,
  type CSSProperties,
} from "react";

import {
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ArrowDown,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  ImagePlus,
  Plus,
  Save,
  Trash2,
  RotateCcw,
} from "lucide-react";

import LightingProductEditor from "./LightingProductEditor";

import {
  calculateLightingCommercial,
  DEFAULT_LIGHTING_BOQ_COLUMNS,
  createDefaultClientFields,
  createDefaultQuotationFields,
  createDefaultLightingTerms,
  normalizeClientFields,
  normalizeQuotationFields,
  normalizeLightingTerms,
  normalizeBoqColumns,
  boqCellValue,
  type LightingQuotation,
  type LightingCustomer,
  type LightingClientField,
  type LightingQuotationField,
  type LightingProduct,
  type LightingBoqColumn,
  type LightingTerm,
} from "./types";

// ============================================================
// CONSTANTS
// ============================================================

const STEPS = [
  "Client Details",
  "Lighting Products",
  "Products BOQ",
  "Commercial",
  "Terms & Conditions",
  "Bank Details",
] as const;

const COMPANY_BANK = {
  account_name: "ALPHANUMERIC INNOVATIONS PVT LTD",
  account_number: "50200123600412",
  bank_name: "HDFC Bank",
  branch: "Hitech City-3",
  ifsc: "HDFC0009607",
};

const NAVY = "#183f76";

const inputStyle: CSSProperties = {
  width: "100%",
  padding: "10px 12px",
  border: "1px solid #d1d5db",
  borderRadius: 7,
  font: "inherit",
  color: "#242424",
  background: "#ffffff",
  boxSizing: "border-box",
};

const cardStyle: CSSProperties = {
  background: "#ffffff",
  border: "1px solid #e2e8f0",
  borderRadius: 12,
  padding: 24,
};

const buttonStyle: CSSProperties = {
  padding: "10px 14px",
  border: "1px solid #dce4ef",
  borderRadius: 8,
  background: "#ffffff",
  color: "#243247",
  cursor: "pointer",
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  gap: 8,
  fontWeight: 600,
  font: "inherit",
};

const primaryStyle: CSSProperties = {
  ...buttonStyle,
  background: NAVY,
  borderColor: NAVY,
  color: "#ffffff",
};

const iconButton: CSSProperties = {
  ...buttonStyle,
  padding: 8,
  flexShrink: 0,
};

const money = (value: number) =>
  "₹" +
  Number(value || 0).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

// ============================================================
// UNIFIED INFORMATION FIELDS
// ============================================================

const DEFAULT_FIELD_ORDER: Record<string, number> = {
  project_name: 0,
  name: 1,
  architect_company: 2,
  phone: 3,
  email: 4,
  site_location: 5,
  quotation_number: 6,
  quotation_date: 7,
  quotation_type: 8,
  address: 9,
};

type UnifiedField =
  | {
      source: "client";
      field: LightingClientField;
    }
  | {
      source: "quotation";
      field: LightingQuotationField;
    };

function fieldIdentity(item: UnifiedField): string {
  if (item.field.id === "architect_company") {
    return "architect_company";
  }

  return item.field.field;
}

function defaultPriority(item: UnifiedField): number {
  return (
    DEFAULT_FIELD_ORDER[fieldIdentity(item)] ?? 100
  );
}

function ensureArchitectField(
  fields: LightingClientField[]
): LightingClientField[] {
  const existingIndex = fields.findIndex(
    (field) =>
      field.id === "architect_company" ||
      (
        field.field === "custom" &&
        field.label.trim().toLowerCase() ===
          "architect company"
      )
  );

  if (existingIndex >= 0) {
    return fields.map((field, index) =>
      index === existingIndex
        ? {
            ...field,
            id: "architect_company",
          }
        : field
    );
  }

  return [
    ...fields,
    {
      id: "architect_company",
      label: "Architect Company",
      field: "custom",
      value: "",
      order: fields.length,
    },
  ];
}

function defaultClientFields(
  customer: LightingCustomer
): LightingClientField[] {
  return ensureArchitectField(
    createDefaultClientFields(customer)
      .filter((field) => field.field !== "address")
      .map((field) => {
        if (field.field === "name") {
          return {
            ...field,
            label: "Client Name",
          };
        }

        if (field.field === "site_location") {
          return {
            ...field,
            label: "Site Location",
          };
        }

        return field;
      })
  );
}

function getUnifiedFields(
  customer: LightingCustomer
): UnifiedField[] {
  const clientFields =
    (customer.fields ?? []) as LightingClientField[];

  const quotationFields =
    (customer.quotation_fields ??
      []) as LightingQuotationField[];

  const result: UnifiedField[] = [
    ...clientFields.map((field) => ({
      source: "client" as const,
      field,
    })),
    ...quotationFields.map((field) => ({
      source: "quotation" as const,
      field,
    })),
  ];

  // All fields must have distinct global positions.
  const validGlobalOrder =
    result.length > 0 &&
    result.every(
      (item) =>
        Number.isInteger(item.field.order) &&
        item.field.order >= 0
    ) &&
    new Set(
      result.map((item) => item.field.order)
    ).size === result.length;

  if (validGlobalOrder) {
    return result.sort(
      (a, b) => a.field.order - b.field.order
    );
  }

  // Older quotations may have overlapping order values
  // in the client and quotation arrays.
  return result.sort((a, b) => {
    const difference =
      defaultPriority(a) - defaultPriority(b);

    if (difference !== 0) return difference;

    return a.field.order - b.field.order;
  });
}

function organizeCustomerFields(
  customer: LightingCustomer,
  quotationNumber: string,
  quotationDate: string
): LightingCustomer {
  const clientFields = ensureArchitectField(
    normalizeClientFields(customer)
  );

  const quotationFields = normalizeQuotationFields(
    customer,
    quotationNumber,
    quotationDate
  );

  const normalizedCustomer = {
    ...customer,
    fields: clientFields,
    quotation_fields: quotationFields,
  };

  const combined = getUnifiedFields(normalizedCustomer);

  return {
    ...customer,
    fields: combined
      .filter((item) => item.source === "client")
      .map((item) => item.field as LightingClientField),

    quotation_fields: combined
      .filter((item) => item.source === "quotation")
      .map((item) => item.field as LightingQuotationField),
  };
}

function initializeInformationFields(
  customer: LightingCustomer,
  quotationNumber: string,
  quotationDate: string
): LightingCustomer {
  const organized = organizeCustomerFields(
    customer,
    quotationNumber,
    quotationDate
  );

  const combined = getUnifiedFields(organized);

  // Older saved quotations use separate order sequences.
  // New quotations use the preferred default sequence.
  // Persist a shared sequence once initialized.
  const updated = combined.map((item, index) => ({
    ...item,
    field: {
      ...item.field,
      order: index,
    },
  }));

  return {
    ...organized,
    fields: updated
      .filter((item) => item.source === "client")
      .map((item) => item.field as LightingClientField),

    quotation_fields: updated
      .filter((item) => item.source === "quotation")
      .map((item) => item.field as LightingQuotationField),
  };
}

// ============================================================
// INITIAL QUOTATION
// ============================================================

function createEmptyQuotation(): LightingQuotation {
  const today = new Date();

  const quotationDate = new Date(
    today.getTime() -
      today.getTimezoneOffset() * 60000
  )
    .toISOString()
    .slice(0, 10);

  let customer: LightingCustomer = {
    name: "",
    phone: "",
    email: "",
    address: "",
    project_name: "",
    site_location: "",
  };

  customer.fields = defaultClientFields(customer);

  customer.quotation_fields =
    createDefaultQuotationFields("", quotationDate);

  customer = initializeInformationFields(
    customer,
    "",
    quotationDate
  );

  return {
    quotation_number: "",
    quotation_date: quotationDate,
    customer,
    cover_image: null,
    closing_image: null,
    products: [],
    commercial: {
      subtotal: 0,
      discount_amount: 0,
      gst_enabled: false,
      gst_percent: 18,
      gst_amount: 0,
      grand_total: 0,
      boq_columns: DEFAULT_LIGHTING_BOQ_COLUMNS.map(
        (column) => ({ ...column })
      ),
    },
    terms_and_conditions: createDefaultLightingTerms(),
    bank_details: { ...COMPANY_BANK },
    signature_image: null,
    status: "Draft",
  };
}

// ============================================================
// PROPS
// ============================================================

type Props = {
  initialQuotation?: LightingQuotation;
  onBack?: () => void;

  onSave?: (
    quotation: LightingQuotation
  ) => Promise<void> | void;

  onPreview?: (
    quotation: LightingQuotation
  ) => Promise<void> | void;

  onDownload?: (
    quotation: LightingQuotation
  ) => Promise<void> | void;
};

// ============================================================
// SIGNATURE
// ============================================================

type SignatureFieldProps = {
  value: string | null;
  onUpload: (
    event: ChangeEvent<HTMLInputElement>
  ) => void;
  onRemove: () => void;
};

function SignatureField({
  value,
  onUpload,
  onRemove,
}: SignatureFieldProps) {
  return (
    <div style={{ ...cardStyle, padding: 18 }}>
      <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>
        Authorized Signature
      </h3>

      <div
        style={{
          height: 135,
          border: "1px dashed #cbd5e1",
          borderRadius: 10,
          background: "#f8fafc",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          overflow: "hidden",
        }}
      >
        {value?.startsWith("data:image/") ? (
          <img
            src={value}
            alt="Authorized Signature"
            style={{
              maxWidth: "100%",
              maxHeight: "100%",
              objectFit: "contain",
            }}
          />
        ) : (
          <div
            style={{
              display: "grid",
              justifyItems: "center",
              gap: 8,
              color: "#64748b",
            }}
          >
            <ImagePlus size={32} />
            <span style={{ fontSize: 12 }}>
              {value
                ? "Stored signature selected"
                : "Default Branding signature will be used"}
            </span>
          </div>
        )}
      </div>

      <div
        style={{
          display: "flex",
          gap: 10,
          marginTop: 14,
          flexWrap: "wrap",
        }}
      >
        <label
          style={{
            ...buttonStyle,
            position: "relative",
            overflow: "hidden",
          }}
        >
          <ImagePlus size={16} />
          Upload Signature

          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            aria-label="Upload authorized signature"
            onChange={onUpload}
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              opacity: 0,
              cursor: "pointer",
            }}
          />
        </label>

        {value && (
          <button
            type="button"
            style={buttonStyle}
            onClick={onRemove}
          >
            <Trash2 size={15} />
            Use Default Signature
          </button>
        )}
      </div>
    </div>
  );
}

// ============================================================
// INFORMATION ROW
// ============================================================

type InformationRowProps = {
  id: string;
  index: number;
  total: number;
  label: string;
  value: string;
  required: boolean;
  date?: boolean;
  maxLength: number;
  onLabel: (value: string) => void;
  onValue: (value: string) => void;
  onMove: (direction: -1 | 1) => void;
  onRemove: () => void;
};

function InformationRow({
  id,
  index,
  total,
  label,
  value,
  required,
  date = false,
  maxLength,
  onLabel,
  onValue,
  onMove,
  onRemove,
}: InformationRowProps) {
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns:
          "minmax(145px, 0.9fr) minmax(175px, 1.3fr) auto",
        alignItems: "center",
        gap: 10,
        padding: "10px 12px",
        borderRadius: 6,
        background:
          index % 2 === 0
            ? "#ffffff"
            : "#f3f3f3",
      }}
    >
      <input
        id={`label_${id}`}
        aria-label={`Field ${index + 1} heading`}
        style={{
          ...inputStyle,
          fontWeight: 600,
        }}
        maxLength={150}
        value={label}
        onChange={(event) =>
          onLabel(event.target.value)
        }
      />

      <input
        id={`value_${id}`}
        aria-label={`${label || "Field"} value`}
        type={date ? "date" : "text"}
        style={inputStyle}
        maxLength={
          date ? undefined : maxLength
        }
        value={value}
        placeholder="Enter value"
        onChange={(event) =>
          onValue(event.target.value)
        }
      />

      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 5,
        }}
      >
        <button
          type="button"
          style={iconButton}
          title="Move field up"
          aria-label={`Move ${label} up`}
          disabled={index === 0}
          onClick={() => onMove(-1)}
        >
          <ArrowUp size={15} />
        </button>

        <button
          type="button"
          style={iconButton}
          title="Move field down"
          aria-label={`Move ${label} down`}
          disabled={index === total - 1}
          onClick={() => onMove(1)}
        >
          <ArrowDown size={15} />
        </button>

        <button
          type="button"
          style={{
            ...iconButton,
            color: "#be123c",
          }}
          title={
            required
              ? "Required field cannot be deleted"
              : "Remove field"
          }
          aria-label={`Remove ${label}`}
          disabled={required}
          onClick={onRemove}
        >
          <Trash2 size={15} />
        </button>
      </div>
    </div>
  );
}

// ============================================================
// MAIN BUILDER
// ============================================================

export default function LightingQuotationBuilder({
  initialQuotation,
  onBack,
  onSave,
  onPreview,
  onDownload,
}: Props) {
  const [quotation, setQuotation] =
    useState<LightingQuotation>(() => {
      if (!initialQuotation) {
        return createEmptyQuotation();
      }

      return {
        ...initialQuotation,
        customer: initializeInformationFields(
          initialQuotation.customer,
          initialQuotation.quotation_number,
          initialQuotation.quotation_date
        ),
        terms_and_conditions: normalizeLightingTerms(
          initialQuotation.terms_and_conditions
        ),
      };
    });

  const [step, setStep] = useState(0);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const [pdfBusy, setPdfBusy] = useState(false);

  const [pdfAction, setPdfAction] = useState<
    "preview" | "download" | null
  >(null);

  const [hasSaved, setHasSaved] = useState(
    Boolean(initialQuotation?.id)
  );

  // ==========================================================
  // DERIVED VALUES
  // ==========================================================

  const commercial = useMemo(
    () =>
      calculateLightingCommercial(
        quotation.products,
        quotation.commercial.discount_amount,
        quotation.commercial.gst_enabled
      ),
    [
      quotation.products,
      quotation.commercial.discount_amount,
      quotation.commercial.gst_enabled,
    ]
  );

  const boqColumns = normalizeBoqColumns(
    quotation.commercial.boq_columns
  );

  const informationFields = getUnifiedFields(
    quotation.customer
  );

  const clientFields = (
    quotation.customer.fields ?? []
  ) as LightingClientField[];

  const quotationFields = (
    quotation.customer.quotation_fields ?? []
  ) as LightingQuotationField[];

  const orderedTerms = useMemo(
    () =>
      [...quotation.terms_and_conditions].sort(
        (a, b) => a.order - b.order
      ),
    [quotation.terms_and_conditions]
  );

  const selectedTermCount = orderedTerms.filter(
    (term) => term.selected && term.text.trim()
  ).length;

  const finalQuotation = useMemo<LightingQuotation>(
    () => ({
      ...quotation,
      cover_image: null,
      closing_image: null,
      customer: {
        ...quotation.customer,
        fields: [...clientFields],
        quotation_fields: [...quotationFields],
      },
      bank_details: { ...COMPANY_BANK },
      terms_and_conditions: normalizeLightingTerms(
        quotation.terms_and_conditions
      ),
      commercial: {
        ...quotation.commercial,
        ...commercial,
        boq_columns: normalizeBoqColumns(
          quotation.commercial.boq_columns
        ),
      },
    }),
    [quotation, commercial]
  );

  function markChanged() {
    setHasSaved(false);
    setMessage("");
  }

  // ==========================================================
  // SAVE SHARED FIELD ORDER AND VALUES
  // ==========================================================

  function saveInformationFields(
    next: UnifiedField[]
  ) {
    const normalized = next.map(
      (item, index) => ({
        ...item,
        field: {
          ...item.field,
          order: index,
        },
      })
    );

    const nextClientFields = normalized
      .filter((item) => item.source === "client")
      .map(
        (item) => item.field as LightingClientField
      );

    const nextQuotationFields = normalized
      .filter(
        (item) => item.source === "quotation"
      )
      .map(
        (item) => item.field as LightingQuotationField
      );

    setQuotation((previous) => {
      const customer: LightingCustomer = {
        ...previous.customer,
        fields: nextClientFields,
        quotation_fields: nextQuotationFields,
      };

      for (const field of nextClientFields) {
        if (field.field !== "custom") {
          customer[field.field] = field.value;
        }
      }

      const quotationNumber = nextQuotationFields.find(
        (item) => item.field === "quotation_number"
      );

      const quotationDate = nextQuotationFields.find(
        (item) => item.field === "quotation_date"
      );

      return {
        ...previous,
        quotation_number:
          quotationNumber?.value ??
          previous.quotation_number,
        quotation_date:
          quotationDate?.value ??
          previous.quotation_date,
        customer,
      };
    });

    markChanged();
  }

  function updateInformationField(
    source: "client" | "quotation",
    id: string,
    patch: { label?: string; value?: string }
  ) {
    saveInformationFields(
      informationFields.map((item): UnifiedField => {
        if (item.source === "client") {
          if (
            source !== "client" ||
            item.field.id !== id
          ) {
            return item;
          }

          return {
            source: "client",
            field: {
              ...item.field,
              ...patch,
            },
          };
        }

        if (
          source !== "quotation" ||
          item.field.id !== id
        ) {
          return item;
        }

        return {
          source: "quotation",
          field: {
            ...item.field,
            ...patch,
          },
        };
      })
    );
  }

  function moveInformationField(
    index: number,
    direction: -1 | 1
  ) {
    const target = index + direction;

    if (
      target < 0 ||
      target >= informationFields.length
    ) {
      return;
    }

    const next = [...informationFields];

    [next[index], next[target]] = [
      next[target],
      next[index],
    ];

    saveInformationFields(next);
  }

  function removeInformationField(
    source: "client" | "quotation",
    id: string
  ) {
    const item = informationFields.find(
      (row) =>
        row.source === source &&
        row.field.id === id
    );

    if (!item) return;

    if (
      (source === "client" &&
        item.field.field === "name") ||
      (source === "quotation" &&
        (
          item.field.field === "quotation_number" ||
          item.field.field === "quotation_date"
        ))
    ) {
      setError(
        "This required field cannot be removed."
      );
      return;
    }

    const remaining = informationFields.filter(
      (row) =>
        !(
          row.source === source &&
          row.field.id === id
        )
    );

    // Preserve all unrelated values and clear the
    // removed standard client field's canonical value.
    if (
      source === "client" &&
      item.field.field !== "custom"
    ) {
      setQuotation((previous) => ({
        ...previous,
        customer: {
          ...previous.customer,
          [item.field.field]: "",
        },
      }));
    }

    saveInformationFields(remaining);
    setError("");
  }

  function addClientField() {
    if (clientFields.length >= 50) {
      setError(
        "Maximum 50 client fields are allowed."
      );
      return;
    }

    saveInformationFields([
      ...informationFields,
      {
        source: "client",
        field: {
          id: `custom_${crypto.randomUUID()}`,
          label: "New Client Field",
          field: "custom",
          value: "",
          order: informationFields.length,
        },
      },
    ]);
  }

  function addQuotationField() {
    if (quotationFields.length >= 50) {
      setError(
        "Maximum 50 quotation fields are allowed."
      );
      return;
    }

    saveInformationFields([
      ...informationFields,
      {
        source: "quotation",
        field: {
          id: `custom_${crypto.randomUUID()}`,
          label: "New Quotation Field",
          field: "custom",
          value: "",
          order: informationFields.length,
        },
      },
    ]);
  }

  function restoreDefaultOrder() {
    const sorted = [...informationFields].sort(
      (a, b) => {
        const difference =
          defaultPriority(a) - defaultPriority(b);

        if (difference !== 0) {
          return difference;
        }

        return a.field.order - b.field.order;
      }
    );

    // Restore only positions, not labels or values.
    saveInformationFields(sorted);
    setError("");
  }

  // ==========================================================
  // PRODUCTS
  // ==========================================================

  function updateProducts(products: LightingProduct[]) {
    setQuotation((previous) => ({
      ...previous,
      products,
    }));

    markChanged();
  }

  // ==========================================================
  // BOQ COLUMNS
  // ==========================================================

  function updateBoqColumns(
    next: LightingBoqColumn[]
  ) {
    if (
      next.length < 1 ||
      next.length > 15
    ) {
      return;
    }

    setQuotation((previous) => ({
      ...previous,
      commercial: {
        ...previous.commercial,
        boq_columns: next,
      },
    }));

    markChanged();
  }

  function addBoqColumn() {
    if (boqColumns.length >= 15) {
      setError(
        "Maximum 15 BOQ columns are allowed."
      );
      return;
    }

    updateBoqColumns([
      ...boqColumns,
      {
        id: `custom_${crypto.randomUUID()}`,
        label: "Custom Column",
        field: "custom",
      },
    ]);
  }

  function renameBoqColumn(
    id: string,
    label: string
  ) {
    updateBoqColumns(
      boqColumns.map((column) =>
        column.id === id
          ? { ...column, label }
          : column
      )
    );
  }

  function removeBoqColumn(id: string) {
    if (boqColumns.length <= 1) {
      setError(
        "At least one BOQ column is required."
      );
      return;
    }

    updateBoqColumns(
      boqColumns.filter(
        (column) => column.id !== id
      )
    );
  }

  function moveBoqColumn(
    index: number,
    direction: -1 | 1
  ) {
    const target = index + direction;

    if (
      target < 0 ||
      target >= boqColumns.length
    ) {
      return;
    }

    const next = [...boqColumns];

    [next[index], next[target]] = [
      next[target],
      next[index],
    ];

    updateBoqColumns(next);
  }

  function updateCustomBoqValue(
    productId: string,
    columnId: string,
    value: string
  ) {
    setQuotation((previous) => ({
      ...previous,
      products: previous.products.map(
        (product) =>
          product.id === productId
            ? {
                ...product,
                boq_values: {
                  ...(product.boq_values ?? {}),
                  [columnId]: value,
                },
              }
            : product
      ),
    }));

    markChanged();
  }

  // ==========================================================
  // TERMS & CONDITIONS
  // ==========================================================

  function setTerms(next: LightingTerm[]) {
    setQuotation((previous) => ({
      ...previous,
      terms_and_conditions: next.map(
        (term, index) => ({
          ...term,
          order: index,
        })
      ),
    }));

    markChanged();
  }

  function updateTerm(id: string, text: string) {
    setTerms(
      orderedTerms.map((term) =>
        term.id === id
          ? { ...term, text }
          : term
      )
    );
  }

  function toggleTerm(
    id: string,
    selected: boolean
  ) {
    setTerms(
      orderedTerms.map((term) =>
        term.id === id
          ? { ...term, selected }
          : term
      )
    );
  }

  function selectAllTerms(selected: boolean) {
    setTerms(
      orderedTerms.map((term) => ({
        ...term,
        selected,
      }))
    );
  }

  function addTerm() {
    if (orderedTerms.length >= 100) {
      setError(
        "Maximum 100 terms are allowed."
      );
      return;
    }

    setTerms([
      ...orderedTerms,
      {
        id: crypto.randomUUID(),
        text: "",
        selected: false,
        order: orderedTerms.length,
      },
    ]);
  }

  function removeTerm(id: string) {
    setTerms(
      orderedTerms.filter(
        (term) => term.id !== id
      )
    );
  }

  function moveTerm(
    index: number,
    direction: -1 | 1
  ) {
    const target = index + direction;

    if (
      target < 0 ||
      target >= orderedTerms.length
    ) {
      return;
    }

    const next = [...orderedTerms];

    [next[index], next[target]] = [
      next[target],
      next[index],
    ];

    setTerms(next);
  }

  function restoreDefaultTerms() {
    setTerms(createDefaultLightingTerms());
  }

  // ==========================================================
  // SIGNATURE
  // ==========================================================

  function uploadSignature(
    event: ChangeEvent<HTMLInputElement>
  ) {
    const file = event.target.files?.[0];

    if (!file) return;

    if (
      ![
        "image/png",
        "image/jpeg",
        "image/webp",
      ].includes(file.type)
    ) {
      setError(
        "Select a PNG, JPG or WebP image."
      );
      event.target.value = "";
      return;
    }

    if (file.size > 2 * 1024 * 1024) {
      setError(
        "Signature image must not exceed 2 MB."
      );
      event.target.value = "";
      return;
    }

    const reader = new FileReader();

    reader.onload = () => {
      if (typeof reader.result === "string") {
        setQuotation((previous) => ({
          ...previous,
          signature_image:
            reader.result as string,
        }));
        markChanged();
      }
    };

    reader.onerror = () => {
      setError(
        "Unable to read the signature image."
      );
    };

    reader.readAsDataURL(file);
    event.target.value = "";
  }

  // ==========================================================
  // VALIDATION
  // ==========================================================

  function validateDraft(): boolean {
    if (!quotation.quotation_number.trim()) {
      setError(
        "Enter a quotation number before saving."
      );
      setStep(0);
      return false;
    }

    if (!quotation.quotation_date) {
      setError(
        "Enter a quotation date before saving."
      );
      setStep(0);
      return false;
    }

    if (!quotation.customer.name.trim()) {
      setError(
        "Enter the client name before saving."
      );
      setStep(0);
      return false;
    }

    if (
      informationFields.some(
        ({ field }) =>
          !field.label.trim() ||
          field.label.length > 150 ||
          field.value.length > 2000
      )
    ) {
      setError(
        "Field headings cannot be empty, and " +
        "values must be within 2000 characters."
      );
      setStep(0);
      return false;
    }

    if (
      quotation.products.some(
        (product) =>
          !Number.isInteger(product.quantity) ||
          product.quantity < 1 ||
          !Number.isFinite(product.unit_price) ||
          product.unit_price < 0
      )
    ) {
      setError(
        "Enter valid product quantities and prices."
      );
      setStep(1);
      return false;
    }

    if (
      boqColumns.some(
        (column) => !column.label.trim()
      )
    ) {
      setError(
        "BOQ column headings cannot be empty."
      );
      setStep(2);
      return false;
    }

    const discount =
      quotation.commercial.discount_amount;

    if (
      !Number.isFinite(discount) ||
      discount < 0
    ) {
      setError(
        "Discount must be a valid non-negative amount."
      );
      setStep(3);
      return false;
    }

    if (
      orderedTerms.some(
        (term) =>
          term.text.length > 5000 ||
          (term.selected && !term.text.trim())
      )
    ) {
      setError(
        "Selected terms must contain text."
      );
      setStep(4);
      return false;
    }

    return true;
  }

  function validateForPdf(): boolean {
    if (!validateDraft()) {
      return false;
    }

    if (quotation.products.length === 0) {
      setError(
        "Add at least one Lighting product before generating the PDF."
      );
      setStep(1);
      return false;
    }

    if (
      quotation.products.some(
        (product) =>
          !product.product_name.trim() ||
          !product.model_number.trim()
      )
    ) {
      setError(
        "Every product requires a product name and model number."
      );
      setStep(1);
      return false;
    }

    if (
      quotation.products.some(
        (product) =>
          product.specifications.some(
            (spec) => !spec.heading.trim()
          )
      )
    ) {
      setError(
        "Product specification headings cannot be empty."
      );
      setStep(1);
      return false;
    }

    if (
      quotation.commercial.discount_amount >
      commercial.subtotal
    ) {
      setError(
        "Discount cannot exceed the quotation subtotal."
      );
      setStep(3);
      return false;
    }

    return true;
  }

  // ==========================================================
  // SAVE AND PDF ACTIONS
  // ==========================================================

  async function saveQuotation() {
    if (!onSave || saving || pdfBusy) return;
    if (!validateDraft()) return;

    setSaving(true);
    setError("");
    setMessage("");

    try {
      await onSave({
        ...finalQuotation,
        status: "Draft",
      });

      setQuotation((previous) => ({
        ...previous,
        status: "Draft",
      }));

      setHasSaved(true);
      setMessage(
        "Lighting quotation draft saved successfully."
      );
    } catch (reason) {
      setHasSaved(false);
      setError(
        reason instanceof Error
          ? reason.message
          : "Unable to save Lighting quotation."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handlePdf(download: boolean) {
    const action = download
      ? onDownload
      : onPreview;

    if (!action || saving || pdfBusy) return;
    if (!validateForPdf()) return;

    setPdfBusy(true);
    setPdfAction(
      download ? "download" : "preview"
    );
    setError("");
    setMessage("");

    try {
      await action(finalQuotation);

      setMessage(
        download
          ? "PDF download started successfully."
          : "PDF preview is ready in the separate tab."
      );
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Unable to generate Lighting PDF."
      );
    } finally {
      setPdfBusy(false);
      setPdfAction(null);
    }
  }

  function changeStep(next: number) {
    if (
      next < 0 ||
      next >= STEPS.length
    ) {
      return;
    }

    setStep(next);
    setError("");
    setMessage("");
    window.scrollTo(0, 0);
  }

  // ==========================================================
  // RENDER
  // ==========================================================

  return (
    <div
      style={{
        display: "grid",
        gap: 20,
        maxWidth: 1250,
        margin: "0 auto",
      }}
    >
      {/* HEADER */}

      <header
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 16,
          flexWrap: "wrap",
        }}
      >
        <div>
          <p
            style={{
              fontSize: 11,
              fontWeight: 700,
              color: "#64748b",
              letterSpacing: 1,
              margin: "0 0 8px",
            }}
          >
            SALES / LIGHTING
          </p>

          <h1
            style={{
              margin: 0,
              fontSize: 27,
              color: "#1e3454",
            }}
          >
            Lighting Quotation
          </h1>

          <p
            style={{
              margin: "7px 0 0",
              fontSize: 13,
              color: "#64748b",
            }}
          >
            {STEPS[step]}
          </p>
        </div>

        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
          }}
        >
          {hasSaved && (
            <span
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 6,
                color: "#047857",
                fontSize: 12,
                fontWeight: 600,
              }}
            >
              <CheckCircle2 size={15} />
              Saved
            </span>
          )}

          {onBack && (
            <button
              type="button"
              style={buttonStyle}
              onClick={onBack}
              disabled={saving || pdfBusy}
            >
              <ArrowLeft size={16} />
              Back
            </button>
          )}
        </div>
      </header>

      {/* NAVIGATION */}

      <nav
        aria-label="Lighting quotation sections"
        style={{
          display: "grid",
          gridTemplateColumns:
            `repeat(${STEPS.length}, minmax(0, 1fr))`,
          gap: 6,
          overflowX: "auto",
        }}
      >
        {STEPS.map((label, index) => {
          const active = step === index;

          return (
            <button
              key={label}
              type="button"
              onClick={() => changeStep(index)}
              aria-current={
                active ? "step" : undefined
              }
              disabled={saving || pdfBusy}
              style={{
                border: "none",
                borderTop:
                  `4px solid ${
                    active ? NAVY : "#e2e8f0"
                  }`,
                padding: "12px 5px",
                background: "transparent",
                color: active
                  ? NAVY
                  : "#64748b",
                fontSize: 11,
                fontWeight: active ? 700 : 500,
                cursor: "pointer",
                minWidth: 80,
              }}
            >
              {label}
            </button>
          );
        })}
      </nav>

      {error && (
        <div
          role="alert"
          style={{
            padding: 14,
            background: "#fff1f2",
            color: "#be123c",
            borderRadius: 9,
          }}
        >
          {error}
        </div>
      )}

      {message && (
        <div
          role="status"
          style={{
            padding: 14,
            background: "#ecfdf5",
            color: "#047857",
            borderRadius: 9,
          }}
        >
          {message}
        </div>
      )}

      {/* ======================================================
          STEP 1 — PROJECT & CLIENT INFORMATION
          ====================================================== */}

      {step === 0 && (
        <section style={cardStyle}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 12,
              flexWrap: "wrap",
              marginBottom: 18,
            }}
          >
            <div>
              <h2
                style={{
                  margin: 0,
                  fontSize: 20,
                  color: "#242424",
                }}
              >
                PROJECT & CLIENT INFORMATION
              </h2>

              <p
                style={{
                  margin: "8px 0 0",
                  fontSize: 13,
                  color: "#666666",
                }}
              >
                Edit field names and values.
                Use arrows to change the order.
                The PDF will use the saved order.
              </p>
            </div>

            <button
              type="button"
              style={buttonStyle}
              onClick={restoreDefaultOrder}
            >
              <RotateCcw size={15} />
              Restore Default Order
            </button>
          </div>

          <div
            style={{
              borderTop: "1px solid #d1d5db",
              paddingTop: 10,
              display: "grid",
              gap: 3,
            }}
          >
            {informationFields.map(
              (item, index) => {
                const field = item.field;

                const required =
                  (
                    item.source === "client" &&
                    field.field === "name"
                  ) ||
                  (
                    item.source === "quotation" &&
                    (
                      field.field === "quotation_number" ||
                      field.field === "quotation_date"
                    )
                  );

                const maxLength =
                  item.source === "quotation"
                    ? field.field === "quotation_number"
                      ? 120
                      : 2000
                    : field.field === "name"
                      ? 200
                      : field.field === "phone"
                        ? 30
                        : field.field === "email"
                          ? 254
                          : field.field === "address"
                            ? 1000
                            : field.field === "project_name"
                              ? 250
                              : field.field === "site_location"
                                ? 500
                                : 2000;

                return (
                  <InformationRow
                    key={`${item.source}_${field.id}`}
                    id={`${item.source}_${field.id}`}
                    index={index}
                    total={informationFields.length}
                    label={field.label}
                    value={field.value}
                    required={required}
                    date={
                      item.source === "quotation" &&
                      field.field === "quotation_date"
                    }
                    maxLength={maxLength}
                    onLabel={(label) =>
                      updateInformationField(
                        item.source,
                        field.id,
                        { label }
                      )
                    }
                    onValue={(value) =>
                      updateInformationField(
                        item.source,
                        field.id,
                        { value }
                      )
                    }
                    onMove={(direction) =>
                      moveInformationField(
                        index,
                        direction
                      )
                    }
                    onRemove={() =>
                      removeInformationField(
                        item.source,
                        field.id
                      )
                    }
                  />
                );
              }
            )}
          </div>

          <div
            style={{
              display: "flex",
              gap: 10,
              flexWrap: "wrap",
              marginTop: 20,
            }}
          >
            <button
              type="button"
              style={buttonStyle}
              disabled={clientFields.length >= 50}
              onClick={addClientField}
            >
              <Plus size={16} />
              Add Client Field
            </button>

            <button
              type="button"
              style={buttonStyle}
              disabled={quotationFields.length >= 50}
              onClick={addQuotationField}
            >
              <Plus size={16} />
              Add Quotation Field
            </button>
          </div>
        </section>
      )}

      {/* ======================================================
          STEP 2 — LIGHTING PRODUCTS
          ====================================================== */}

      {step === 1 && (
        <LightingProductEditor
          products={quotation.products}
          onChange={updateProducts}
        />
      )}

      {/* ======================================================
          STEP 3 — PRODUCTS BOQ
          ====================================================== */}

      {step === 2 && (
        <section style={cardStyle}>
          <h2
            style={{
              margin: "0 0 10px",
              fontSize: 19,
            }}
          >
            Products BOQ
          </h2>

          <p
            style={{
              fontSize: 13,
              color: "#64748b",
              margin: "0 0 20px",
            }}
          >
            Rename, reorder, add or remove columns.
            Existing data mappings remain automatic.
          </p>

          <div
            style={{
              display: "grid",
              gap: 10,
            }}
          >
            {boqColumns.map((column, index) => (
              <div
                key={column.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 8,
                }}
              >
                <input
                  aria-label={`Column ${index + 1} heading`}
                  style={{
                    ...inputStyle,
                    flex: 1,
                  }}
                  maxLength={100}
                  value={column.label}
                  onChange={(event) =>
                    renameBoqColumn(
                      column.id,
                      event.target.value
                    )
                  }
                />

                <button
                  type="button"
                  style={iconButton}
                  title="Move column up"
                  disabled={index === 0}
                  onClick={() =>
                    moveBoqColumn(index, -1)
                  }
                >
                  <ArrowUp size={15} />
                </button>

                <button
                  type="button"
                  style={iconButton}
                  title="Move column down"
                  disabled={
                    index === boqColumns.length - 1
                  }
                  onClick={() =>
                    moveBoqColumn(index, 1)
                  }
                >
                  <ArrowDown size={15} />
                </button>

                <button
                  type="button"
                  style={{
                    ...iconButton,
                    color: "#be123c",
                  }}
                  title="Remove column"
                  disabled={boqColumns.length <= 1}
                  onClick={() =>
                    removeBoqColumn(column.id)
                  }
                >
                  <Trash2 size={15} />
                </button>
              </div>
            ))}

            <button
              type="button"
              style={{
                ...buttonStyle,
                alignSelf: "flex-start",
              }}
              disabled={boqColumns.length >= 15}
              onClick={addBoqColumn}
            >
              <Plus size={16} />
              Add Custom Column
            </button>
          </div>

          <div
            style={{
              overflowX: "auto",
              marginTop: 25,
            }}
          >
            <table
              style={{
                width: "100%",
                borderCollapse: "collapse",
                textAlign: "left",
              }}
            >
              <thead>
                <tr>
                  {boqColumns.map((column) => (
                    <th
                      key={column.id}
                      style={{
                        padding: 12,
                        borderBottom:
                          "2px solid #e2e8f0",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {column.label}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {quotation.products.map(
                  (product, index) => (
                    <tr key={product.id}>
                      {boqColumns.map((column) => (
                        <td
                          key={column.id}
                          style={{
                            padding: 10,
                            borderBottom:
                              "1px solid #e2e8f0",
                          }}
                        >
                          {column.field === "custom" ? (
                            <input
                              style={{
                                ...inputStyle,
                                minWidth: 125,
                              }}
                              maxLength={500}
                              value={
                                product.boq_values?.[
                                  column.id
                                ] ?? ""
                              }
                              onChange={(event) =>
                                updateCustomBoqValue(
                                  product.id,
                                  column.id,
                                  event.target.value
                                )
                              }
                            />
                          ) : column.field === "price" ||
                            column.field === "amount" ? (
                            money(
                              column.field === "price"
                                ? product.unit_price
                                : product.quantity *
                                    product.unit_price
                            )
                          ) : (
                            boqCellValue(
                              product,
                              index,
                              column
                            )
                          )}
                        </td>
                      ))}
                    </tr>
                  )
                )}
              </tbody>
            </table>
          </div>

          {quotation.products.length === 0 && (
            <p style={{ color: "#64748b" }}>
              No products added.
            </p>
          )}

          <div
            style={{
              textAlign: "right",
              fontSize: 20,
              fontWeight: 700,
              marginTop: 20,
            }}
          >
            Subtotal: {money(commercial.subtotal)}
          </div>
        </section>
      )}

      {/* ======================================================
          STEP 4 — COMMERCIAL
          ====================================================== */}

      {step === 3 && (
        <section style={cardStyle}>
          <h2
            style={{
              margin: "0 0 22px",
              fontSize: 19,
            }}
          >
            Commercial
          </h2>

          <div
            style={{
              display: "grid",
              gap: 20,
              maxWidth: 600,
            }}
          >
            <label>
              <strong>Discount Amount (₹)</strong>

              <input
                type="number"
                min="0"
                step="0.01"
                style={{
                  ...inputStyle,
                  marginTop: 8,
                }}
                value={
                  quotation.commercial.discount_amount
                }
                onChange={(event) => {
                  setQuotation((previous) => ({
                    ...previous,
                    commercial: {
                      ...previous.commercial,
                      discount_amount: Math.max(
                        0,
                        Number(event.target.value) || 0
                      ),
                    },
                  }));

                  markChanged();
                }}
              />
            </label>

            <label
              style={{
                display: "flex",
                alignItems: "center",
                gap: 12,
                fontWeight: 600,
              }}
            >
              <input
                type="checkbox"
                checked={
                  quotation.commercial.gst_enabled
                }
                onChange={(event) => {
                  setQuotation((previous) => ({
                    ...previous,
                    commercial: {
                      ...previous.commercial,
                      gst_enabled:
                        event.target.checked,
                    },
                  }));

                  markChanged();
                }}
              />
              Enable GST (18%)
            </label>

            <div
              style={{
                background: "#f8fafc",
                border: "1px solid #e2e8f0",
                padding: 22,
                borderRadius: 12,
                display: "grid",
                gap: 14,
              }}
            >
              <div>
                Subtotal:{" "}
                <strong>
                  {money(commercial.subtotal)}
                </strong>
              </div>

              {quotation.commercial.discount_amount > 0 && (
                <div>
                  Discount:{" "}
                  <strong>
                    −{" "}
                    {money(
                      quotation.commercial.discount_amount
                    )}
                  </strong>
                </div>
              )}

              {commercial.gst_enabled && (
                <div>
                  GST (18%):{" "}
                  <strong>
                    {money(commercial.gst_amount)}
                  </strong>
                </div>
              )}

              <div
                style={{
                  borderTop: "1px solid #cbd5e1",
                  paddingTop: 14,
                  fontSize: 22,
                  color: NAVY,
                  fontWeight: 700,
                }}
              >
                Grand Total:{" "}
                {money(commercial.grand_total)}
              </div>
            </div>
          </div>
        </section>
      )}

      {/* ======================================================
          STEP 5 — TERMS & CONDITIONS
          ====================================================== */}

      {step === 4 && (
        <section style={cardStyle}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: 12,
              marginBottom: 20,
            }}
          >
            <div>
              <h2 style={{ margin: 0, fontSize: 19 }}>
                Terms & Conditions
              </h2>

              <p
                style={{
                  color: "#64748b",
                  fontSize: 12,
                  margin: "8px 0 0",
                }}
              >
                {selectedTermCount} selected of{" "}
                {orderedTerms.length} terms.
                Only selected terms appear in the PDF.
              </p>
            </div>

            <div
              style={{
                display: "flex",
                flexWrap: "wrap",
                gap: 8,
              }}
            >
              <button
                type="button"
                style={buttonStyle}
                onClick={() => selectAllTerms(true)}
              >
                Select All
              </button>

              <button
                type="button"
                style={buttonStyle}
                onClick={() => selectAllTerms(false)}
              >
                Unselect All
              </button>

              <button
                type="button"
                style={buttonStyle}
                onClick={restoreDefaultTerms}
              >
                <RotateCcw size={15} />
                Restore 12 Defaults
              </button>
            </div>
          </div>

          <div style={{ display: "grid", gap: 14 }}>
            {orderedTerms.map((term, index) => (
              <div
                key={term.id}
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: 10,
                  padding: 12,
                  background: term.selected
                    ? "#ffffff"
                    : "#f8fafc",
                  border: "1px solid #e2e8f0",
                  borderRadius: 10,
                  opacity: term.selected ? 1 : 0.78,
                }}
              >
                <input
                  type="checkbox"
                  aria-label={`Select term ${index + 1}`}
                  checked={term.selected}
                  onChange={(event) =>
                    toggleTerm(
                      term.id,
                      event.target.checked
                    )
                  }
                  style={{
                    marginTop: 13,
                    width: 17,
                    height: 17,
                    flexShrink: 0,
                  }}
                />

                <span
                  style={{
                    paddingTop: 10,
                    minWidth: 24,
                    fontWeight: 600,
                    color: "#475569",
                  }}
                >
                  {index + 1}.
                </span>

                <textarea
                  aria-label={`Term ${index + 1}`}
                  rows={term.text.length > 250 ? 5 : 3}
                  maxLength={5000}
                  style={{
                    ...inputStyle,
                    resize: "vertical",
                    flex: 1,
                  }}
                  value={term.text}
                  onChange={(event) =>
                    updateTerm(
                      term.id,
                      event.target.value
                    )
                  }
                />

                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 6,
                  }}
                >
                  <button
                    type="button"
                    style={iconButton}
                    aria-label={`Move term ${index + 1} up`}
                    disabled={index === 0}
                    onClick={() => moveTerm(index, -1)}
                  >
                    <ArrowUp size={15} />
                  </button>

                  <button
                    type="button"
                    style={iconButton}
                    aria-label={`Move term ${index + 1} down`}
                    disabled={
                      index === orderedTerms.length - 1
                    }
                    onClick={() => moveTerm(index, 1)}
                  >
                    <ArrowDown size={15} />
                  </button>

                  <button
                    type="button"
                    style={{
                      ...iconButton,
                      color: "#be123c",
                    }}
                    aria-label={`Remove term ${index + 1}`}
                    onClick={() => removeTerm(term.id)}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              </div>
            ))}

            <button
              type="button"
              style={{
                ...buttonStyle,
                alignSelf: "flex-start",
              }}
              disabled={orderedTerms.length >= 100}
              onClick={addTerm}
            >
              <Plus size={16} />
              Add Term
            </button>
          </div>
        </section>
      )}

      {/* ======================================================
          STEP 6 — BANK DETAILS
          ====================================================== */}

      {step === 5 && (
        <section style={cardStyle}>
          <h2
            style={{
              margin: "0 0 22px",
              fontSize: 19,
            }}
          >
            Bank Details
          </h2>

          <div
            style={{
              border: "1px solid #e2e8f0",
              borderRadius: 10,
              overflow: "hidden",
            }}
          >
            {(
              [
                ["Account Name", COMPANY_BANK.account_name],
                ["Account Number", COMPANY_BANK.account_number],
                ["Bank", COMPANY_BANK.bank_name],
                ["Branch", COMPANY_BANK.branch],
                ["IFSC", COMPANY_BANK.ifsc],
              ] as const
            ).map(([label, value], index) => (
              <div
                key={label}
                style={{
                  display: "grid",
                  gridTemplateColumns:
                    "minmax(130px, 170px) minmax(0, 1fr)",
                  gap: 12,
                  padding: "13px 15px",
                  background:
                    index % 2 === 0
                      ? "#f8fafc"
                      : "#ffffff",
                }}
              >
                <strong>{label}</strong>
                <span>{value}</span>
              </div>
            ))}
          </div>

          <div style={{ marginTop: 24 }}>
            <SignatureField
              value={quotation.signature_image}
              onUpload={uploadSignature}
              onRemove={() => {
                setQuotation((previous) => ({
                  ...previous,
                  signature_image: null,
                }));

                markChanged();
              }}
            />
          </div>
        </section>
      )}

      {/* PDF STATUS */}

      {pdfBusy && (
        <div
          role="status"
          aria-live="polite"
          style={{
            display: "flex",
            alignItems: "center",
            gap: 14,
            padding: "16px 18px",
            border: "1px solid #bfdbfe",
            background: "#eff6ff",
            borderRadius: 10,
            color: NAVY,
          }}
        >
          <strong>
            {pdfAction === "download"
              ? "Preparing PDF Download..."
              : "Generating PDF Preview..."}
          </strong>
        </div>
      )}

      {/* PDF ACTIONS */}

      <div
        style={{
          display: "flex",
          justifyContent: "flex-end",
          alignItems: "center",
          gap: 12,
          flexWrap: "wrap",
        }}
      >
        <button
          type="button"
          style={buttonStyle}
          disabled={saving || pdfBusy || !onPreview}
          onClick={() => void handlePdf(false)}
        >
          <Eye size={16} />
          Preview PDF
        </button>

        <button
          type="button"
          style={primaryStyle}
          disabled={saving || pdfBusy || !onDownload}
          onClick={() => void handlePdf(true)}
        >
          <Download size={16} />
          Download PDF
        </button>
      </div>

      {/* FOOTER */}

      <footer
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
          padding: "18px 0 28px",
          borderTop: "1px solid #e2e8f0",
        }}
      >
        <button
          type="button"
          style={buttonStyle}
          disabled={step === 0 || saving || pdfBusy}
          onClick={() => changeStep(step - 1)}
        >
          <ArrowLeft size={16} />
          Previous
        </button>

        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            flexWrap: "wrap",
          }}
        >
          <span
            style={{
              fontSize: 12,
              color: "#64748b",
            }}
          >
            Step {step + 1} of {STEPS.length}
          </span>

          <button
            type="button"
            style={buttonStyle}
            disabled={saving || pdfBusy || !onSave}
            onClick={() => void saveQuotation()}
          >
            {saving ? (
              <>
                <FileText size={16} />
                Saving...
              </>
            ) : (
              <>
                <Save size={16} />
                Save Draft
              </>
            )}
          </button>

          {step < STEPS.length - 1 ? (
            <button
              type="button"
              style={primaryStyle}
              disabled={saving || pdfBusy}
              onClick={() => changeStep(step + 1)}
            >
              Next
              <ArrowRight size={16} />
            </button>
          ) : (
            <button
              type="button"
              style={primaryStyle}
              disabled={saving || pdfBusy || !onSave}
              onClick={() => void saveQuotation()}
            >
              <CheckCircle2 size={16} />
              Save Quotation
            </button>
          )}
        </div>
      </footer>
    </div>
  );
}
