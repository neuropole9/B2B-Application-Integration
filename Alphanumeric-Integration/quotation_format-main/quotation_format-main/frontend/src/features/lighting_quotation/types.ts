
export type LightingSpecification = {
  id: string;
  heading: string;
  value: string;
};

export type LightingBoqField =
  | "serial"
  | "product"
  | "model"
  | "qty"
  | "price"
  | "amount"
  | "custom";

export type LightingBoqColumn = {
  id: string;
  label: string;
  field: LightingBoqField;
};

export const DEFAULT_LIGHTING_BOQ_COLUMNS: LightingBoqColumn[] = [
  { id: "serial", label: "S.No", field: "serial" },
  { id: "product", label: "Product", field: "product" },
  { id: "qty", label: "Qty", field: "qty" },
  { id: "price", label: "Price", field: "price" },
  { id: "amount", label: "Amount", field: "amount" },
];

export type LightingCustomerFieldKey =
  | "name"
  | "phone"
  | "email"
  | "address"
  | "project_name"
  | "site_location";

export type LightingClientField = {
  id: string;
  label: string;
  field: LightingCustomerFieldKey | "custom";
  value: string;
  order: number;
};

export type LightingQuotationFieldKey =
  | "quotation_number"
  | "quotation_date"
  | "quotation_type"
  | "custom";

export type LightingQuotationField = {
  id: string;
  label: string;
  field: LightingQuotationFieldKey;
  value: string;
  order: number;
};

export type LightingCustomer = {
  name: string;
  phone: string;
  email: string;
  address: string;
  project_name: string;
  site_location: string;
  fields?: LightingClientField[];

  // Stored inside the existing customer JSON column.
  // This avoids requiring a new PostgreSQL column.
  quotation_fields?: LightingQuotationField[];
};

export const DEFAULT_CLIENT_LABELS: Record<
  LightingCustomerFieldKey,
  string
> = {
  name: "Customer Name",
  phone: "Phone Number",
  email: "Email",
  address: "Customer Address",
  project_name: "Project Name",
  site_location: "Site Location",
};

export function createDefaultClientFields(
  customer?: Partial<LightingCustomer>
): LightingClientField[] {
  const keys: LightingCustomerFieldKey[] = [
    "name",
    "phone",
    "email",
    "project_name",
    "site_location",
    "address",
  ];

  return keys.map((key, index) => ({
    id: key,
    label: DEFAULT_CLIENT_LABELS[key],
    field: key,
    value: customer?.[key] ?? "",
    order: index,
  }));
}

export function normalizeClientFields(
  customer: LightingCustomer
): LightingClientField[] {
  if (!Array.isArray(customer.fields)) {
    return createDefaultClientFields(customer);
  }

  const valid = new Set<LightingCustomerFieldKey>([
    "name",
    "phone",
    "email",
    "address",
    "project_name",
    "site_location",
  ]);

  const fields: LightingClientField[] = customer.fields
    .filter(
      (item) =>
        item &&
        typeof item.id === "string" &&
        typeof item.label === "string"
    )
    .map((item, index) => {
      const field: LightingClientField["field"] =
        item.field !== "custom" &&
        valid.has(item.field as LightingCustomerFieldKey)
          ? item.field
          : "custom";

      const value =
        field === "custom"
          ? item.value ?? ""
          : customer[field as LightingCustomerFieldKey] ?? "";

      return {
        id: item.id,
        label: item.label,
        field,
        value,
        order:
          Number.isInteger(item.order) && item.order >= 0
            ? item.order
            : index,
      };
    })
    .sort((a, b) => a.order - b.order);

  if (!fields.some((item) => item.field === "name")) {
    fields.unshift({
      id: "name",
      label: DEFAULT_CLIENT_LABELS.name,
      field: "name",
      value: customer.name ?? "",
      order: 0,
    });
  }

  return fields.map((item, index) => ({
    ...item,
    order: index,
  }));
}

export function createDefaultQuotationFields(
  number = "",
  date = ""
): LightingQuotationField[] {
  return [
    {
      id: "quotation_number",
      label: "Quotation Number",
      field: "quotation_number",
      value: number,
      order: 0,
    },
    {
      id: "quotation_date",
      label: "Quotation Date",
      field: "quotation_date",
      value: date,
      order: 1,
    },
    {
      id: "quotation_type",
      label: "Quotation Type",
      field: "quotation_type",
      value: "Lighting Quotation",
      order: 2,
    },
  ];
}

export function normalizeQuotationFields(
  customer: LightingCustomer,
  number: string,
  date: string
): LightingQuotationField[] {
  const saved = customer.quotation_fields;

  if (!Array.isArray(saved)) {
    return createDefaultQuotationFields(number, date);
  }

  const valid = new Set<LightingQuotationFieldKey>([
    "quotation_number",
    "quotation_date",
    "quotation_type",
    "custom",
  ]);

  const result: LightingQuotationField[] = saved
    .filter(
      (item) =>
        item &&
        typeof item.id === "string" &&
        typeof item.label === "string"
    )
    .map((item, index) => {
      const field = valid.has(item.field)
        ? item.field
        : "custom";

      return {
        id: item.id,
        label: item.label,
        field,
        value:
          field === "quotation_number"
            ? number
            : field === "quotation_date"
              ? date
              : typeof item.value === "string"
                ? item.value
                : "",
        order:
          Number.isInteger(item.order) && item.order >= 0
            ? item.order
            : index,
      };
    })
    .sort((a, b) => a.order - b.order);

  for (const required of [
    "quotation_number",
    "quotation_date",
  ] as const) {
    if (!result.some((item) => item.field === required)) {
      result.push({
        id: required,
        label:
          required === "quotation_number"
            ? "Quotation Number"
            : "Quotation Date",
        field: required,
        value:
          required === "quotation_number"
            ? number
            : date,
        order: result.length,
      });
    }
  }

  return result.map((item, index) => ({
    ...item,
    order: index,
  }));
}

export type LightingProduct = {
  id: string;
  model_number: string;
  product_name: string;
  image_1: string | null;
  image_2: string | null;
  specifications: LightingSpecification[];
  quantity: number;
  unit_price: number;
  total: number;
  display_order: number;
  boq_values?: Record<string, string>;
};

export type LightingCommercial = {
  subtotal: number;
  discount_amount: number;
  gst_enabled: boolean;
  gst_percent: number;
  gst_amount: number;
  grand_total: number;
  boq_columns?: LightingBoqColumn[];
};

export type LightingBankDetails = {
  account_name: string;
  account_number: string;
  bank_name: string;
  branch: string;
  ifsc: string;
};

export type LightingTerm = {
  id: string;
  text: string;
  selected: boolean;
  order: number;
};

export const DEFAULT_LIGHTING_TERMS: string[] = [
  "Quotation shall remain valid for 15 days from the date of quotation unless otherwise stated. Prices and commercial terms may be revised after expiry of the validity period.",
  "Delivery time 2 to 3 weeks against advance payment.",
  "60% advance along with Purchase Order.",
  "30% before dispatch Material.",
  "10% balance against delivery / commissioning, as applicable.",
  "GST 18% and other statutory taxes/duties shall be charged extra as applicable unless specifically stated otherwise. Any increase in the cost of major components, statutory duties, freight, or other unavoidable costs after quotation validity may be subject to revision with mutual agreement.",
  "The manufacturer warrants the supplied panels against manufacturing defects and defective workmanship for 12 months from the date of commissioning or 18 months from the date of dispatch, whichever occurs earlier, unless a different warranty period is specifically stated in the quotation.",
  "Any change in specifications, design, component make, rating, quantity, enclosure dimensions, protection scheme, or accessories after order confirmation shall be treated as a variation.",
  "The delivery period shall be as mentioned in the quotation and shall be calculated from the later of:\n\nReceipt of confirmed Purchase Order.\nReceipt of agreed advance payment.\nReceipt of complete technical information.",
  "The quoted price is based on the scope, quantities, specifications, and assumptions stated in our offer. Any changes in scope, specifications, quantities, statutory requirements, or site conditions may result in additional cost and/or extension of time.",
  "The Client shall provide, as applicable:\n\nClear and safe access to the site.\nRequired work fronts and site facilities.\nElectricity required for execution, unless specifically included in our scope.\nTimely approvals and decisions.\nNecessary statutory permissions and site-related clearances.",
  "Testing and commissioning shall be performed in accordance with the agreed specifications and applicable standards. The Client shall provide necessary utilities, operating personnel, raw materials, and other requirements where applicable.",
];

export function createDefaultLightingTerms(): LightingTerm[] {
  return DEFAULT_LIGHTING_TERMS.map((text, index) => ({
    id: `default_${index + 1}`,
    text,
    selected: true,
    order: index,
  }));
}

export function normalizeLightingTerms(
  value: unknown
): LightingTerm[] {
  if (!Array.isArray(value)) {
    return createDefaultLightingTerms();
  }

  return value
    .map((entry, index): LightingTerm => {
      if (typeof entry === "string") {
        return {
          id: `legacy_${index + 1}`,
          text: entry,
          selected: true,
          order: index,
        };
      }

      if (entry && typeof entry === "object") {
        const item = entry as Partial<LightingTerm>;

        return {
          id:
            typeof item.id === "string" && item.id
              ? item.id
              : `legacy_${index + 1}`,
          text:
            typeof item.text === "string"
              ? item.text
              : "",
          selected:
            typeof item.selected === "boolean"
              ? item.selected
              : true,
          order:
            Number.isInteger(item.order) &&
            (item.order ?? -1) >= 0
              ? item.order!
              : index,
        };
      }

      return {
        id: `legacy_${index + 1}`,
        text: "",
        selected: false,
        order: index,
      };
    })
    .sort((a, b) => a.order - b.order)
    .map((item, index) => ({
      ...item,
      order: index,
    }));
}

export type LightingQuotation = {
  id?: string;
  quotation_number: string;
  quotation_date: string;
  customer: LightingCustomer;
  cover_image: string | null;
  closing_image: string | null;
  products: LightingProduct[];
  commercial: LightingCommercial;
  terms_and_conditions: LightingTerm[];
  bank_details: LightingBankDetails;
  signature_image: string | null;
  status: "Draft" | "Pending" | "Completed";
  created_by?: string;
  created_at?: string;
  updated_at?: string;
};

const moneyRound = (value: number): number =>
  Math.round((value + Number.EPSILON) * 100) / 100;

export function calculateLightingCommercial(
  products: LightingProduct[],
  discountAmount: number,
  gstEnabled: boolean
): LightingCommercial {
  const subtotal = moneyRound(
    products.reduce(
      (sum, item) =>
        sum + moneyRound(item.quantity * item.unit_price),
      0
    )
  );

  const discount = Math.max(
    0,
    Math.min(
      subtotal,
      Number.isFinite(discountAmount) ? discountAmount : 0
    )
  );

  const taxable = moneyRound(subtotal - discount);
  const gst = gstEnabled
    ? moneyRound(taxable * 0.18)
    : 0;

  return {
    subtotal,
    discount_amount: moneyRound(discount),
    gst_enabled: gstEnabled,
    gst_percent: 18,
    gst_amount: gst,
    grand_total: moneyRound(taxable + gst),
  };
}

export function normalizeBoqColumns(
  columns?: LightingBoqColumn[]
): LightingBoqColumn[] {
  if (Array.isArray(columns) && columns.length > 0) {
    return columns;
  }

  return DEFAULT_LIGHTING_BOQ_COLUMNS.map(
    (column) => ({ ...column })
  );
}

export function boqCellValue(
  product: LightingProduct,
  index: number,
  column: LightingBoqColumn
): string {
  switch (column.field) {
    case "serial":
      return String(index + 1);
    case "product":
      return product.product_name;
    case "model":
      return product.model_number;
    case "qty":
      return String(product.quantity);
    case "price":
      return product.unit_price.toFixed(2);
    case "amount":
      return (
        product.quantity * product.unit_price
      ).toFixed(2);
    case "custom":
      return product.boq_values?.[column.id] ?? "";
  }
}

export function createLightingProduct(
  displayOrder = 1
): LightingProduct {
  return {
    id: crypto.randomUUID(),
    model_number: "",
    product_name: "",
    image_1: null,
    image_2: null,
    specifications: [
      "Model No",
      "Wattage",
      "Input Voltage",
      "CCT",
      "CRI",
      "Beam Angle",
      "Reflector Color",
      "Body Color",
      "Size",
      "Cutout",
      "LED Make",
      "LED Source",
      "Operating Temperature",
      "Burning Hours",
      "IP Rating",
      "Driver",
      "Protocols",
      "Warranty",
      "Body Material",
    ].map((heading) => ({
      id: crypto.randomUUID(),
      heading,
      value: "",
    })),
    quantity: 1,
    unit_price: 0,
    total: 0,
    display_order: displayOrder,
    boq_values: {},
  };
}

export function calculateLightingProductTotal(
  product: LightingProduct
): number {
  const quantity = Number(product.quantity) || 0;
  const price = Number(product.unit_price) || 0;

  return Math.round(
    (quantity * price + Number.EPSILON) * 100
  ) / 100;
}
