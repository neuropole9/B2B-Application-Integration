import { nanoid } from "nanoid";
import type { AppState, Customer, Quotation, QuoteColumn, QuoteRow, SpecGroup, SpecPair } from "./types";
import { DEFAULT_SIGNATURE_SELECTION } from "./types";

const now = () => new Date().toISOString();

export const defaultColumns = (): QuoteColumn[] => [
  { id: "serial", header: "S.No.", type: "number", role: "serial", width: 8 },
  { id: "description", header: "Description", type: "text", role: "description", width: 38 },
  { id: "unit", header: "Unit", type: "text", role: "unit", width: 13 },
  { id: "quantity", header: "Quantity", type: "quantity", role: "quantity", width: 12 },
  { id: "rate", header: "Rate", type: "currency", role: "rate", width: 14 },
  { id: "amount", header: "Amount", type: "amount", role: "amount", width: 15 }
];

export const makeRow = (columns: QuoteColumn[], values: Record<string, string> = {}): QuoteRow => ({
  id: nanoid(),
  cells: Object.fromEntries(
    columns.map((column) => [
      column.id,
      {
        value: values[column.id] ?? "",
        kind:
          values[column.id] === "Included"
            ? "included"
            : values[column.id] === "Client Scope"
              ? "client-scope"
              : values[column.id] === "0"
                ? "zero"
                : values[column.id]
                  ? "priced"
                  : "blank"
      }
    ])
  )
});

const columns = defaultColumns();

export const seedCustomers = (): Customer[] => [
  {
    id: "cust-hyderabad",
    companyName: "Hyderabad Marketers Private Limited",
    contactPerson: "",
    address: "Sri Nilayam, Kavuri Hills, Madhapur, Hyderabad",
    email: "",
    phone: "",
    archived: false,
    updatedAt: now()
  }
];

/** Reference values transcribed from pages 5-7 of the supplied seven-page quotation.
 * This is reference data, NOT a manufacturer-certified specification sheet. */
const specPair = (label: string, value: string): SpecPair => ({ id: nanoid(), label, value });
const specGroup = (title: string, rows: Array<Array<[string, string]>>): SpecGroup => ({
  id: nanoid(), title,
  rows: rows.map((pairs) => ({ id: nanoid(), pairs: pairs.map(([label, value]) => specPair(label, value)) }))
});
export const defaultSpecificationGroups = (): SpecGroup[] => [
  specGroup("Module", [
    [["Pixel Pitch", "4 mm"], ["Pixel Density", "62,500 dots/m²"]],
    [["Configuration", "1R1G1B"], ["LED Lamp", "SMD1921/2525"]],
    [["Size (W × H × D)", "320 × 160 × 18 mm"], ["Weight", "0.52 ± 0.01 kg"]],
    [["Structure", "Lamp & IC on same PCB"], ["Resolution", "80 × 40 = 3,200 dots"]],
    [["Input Voltage (DC)", "4.5 ± 0.1 V"], ["Maximum Current", "≤10.34 A"]],
    [["Power Consumption", "≤47 W"], ["Driving Method", "Constant current, 1/10 scan"]],
    [["40 A power supply supports", "2–3 modules"], ["80 A power supply supports", "5–6 modules"]],
    [["40 A PFC power supply supports", "3–4 modules"], ["50 A power supply supports", "3–4 modules"]]
  ]),
  specGroup("Cabinet", [
    [["Cabinet Size (W × H × D)", "960 × 960 × 104.5 mm (with module and cabinet); 960 × 960 × 169.5 mm (with module, cabinet and connector)"]],
    [["Cabinet Pixel Density", "240 × 240 = 57,600 dots"]],
    [["Cabinet Area", "0.9216 m²"]],
    [["Cabinet Weight", "30.3 ± 0.5 kg"]],
    [["Cabinet Max Power Consumption", "≤838 W"]],
    [["Average Power Consumption (1/3 max)", "≤279 W"]],
    [["Distribution Power (supply capacity 78%)", "≤1,074 W"]]
  ]),
  specGroup("Screen", [
    [["Brightness", "4,600–5,000 cd/m²"], ["Brightness Uniformity", ">0.95"]],
    [["Horizontal Viewing Angle", "140° ± 10°"], ["Vertical Viewing Angle", "130° ± 10°"]],
    [["Best Viewing Distance", "≥4 m"], ["Black Spot Ratio", "<0.0003 (0 on factory shipment, per source)"]],
    [["Max Power Consumption", "≤909 W/m²"], ["Operation Environment", "Outdoor"]],
    [["Grayscale", "14–16 bits per RGB channel"], ["Display Color", "4,398 billion (source value; verify)"]],
    [["Frame Frequency", "≥60 frames/sec"], ["Refresh Frequency", "≥4,200 Hz"]],
    [["Control Mode", "Computer control; point-to-point; video synchronization; real-time display"], ["Brightness Adjustment", "256-step manual / automatic"]],
    [["Life Span", "≥100,000 hours"], ["Average Failure-Free Time", "≥10,000 hours"]],
    [["Attenuation (after 3 years)", "≤15%"], ["Operating Humidity", "10%–90% RH"]]
  ])
];

export const makeQuotation = (customerId = "cust-hyderabad", number = "ANI/QTN/2026-0001"): Quotation => ({
  id: nanoid(),
  status: "draft",
  quoteNumber: number,
  revision: 0,
  date: "2026-09-16",
  customerId,
  panel: "P4 Outdoor Pro (Q4-10S-MPRO-1921-2525)",
  projectType: "P4 Outdoor fixed LED wall",
  currency: "INR",
  projectName: "",
  siteLocation: "Hitech City, Hyderabad",
  subject: "Quotation for LED display system",
  validity: "15 days",
  referenceNumber: "",
  preparedBy: "",
  projectSummary: "",
  equipment: {
    cabinetSize: "960mm x 960mm",
    cabinetQuantity: "81",
    moduleSize: "320 x 160",
    moduleDot: "40 x 80",
    screenHeightMm: "8640",
    screenWidthMm: "8640",
    screenHeightFt: "28.35",
    screenWidthFt: "28.35"
  },
  columns,
  rows: [
    makeRow(columns, { description: "P4 Outdoor Video wall", unit: "Set", quantity: "1", rate: "4110000" }),
    makeRow(columns, { description: "Video processor X20 (4k)", unit: "Nos", quantity: "1", rate: "195000" }),
    makeRow(columns, { description: "Receiving cards", unit: "Included", quantity: "", rate: "Included" }),
    makeRow(columns, { description: "SMPS", unit: "Included", quantity: "", rate: "Included" }),
    makeRow(columns, { description: "Servo Stabilizer 80 kVA", unit: "Client Scope", quantity: "1", rate: "Client Scope" }),
    makeRow(columns, { description: "MS Cabinet", unit: "Included", quantity: "", rate: "Included" }),
    makeRow(columns, { description: "LED wall installation charges", unit: "Set", quantity: "1", rate: "75000" }),
    makeRow(columns, { description: "Networking", unit: "Client Scope", rate: "Client Scope" }),
    makeRow(columns, { description: "MS Structure", unit: "Client Scope", rate: "Client Scope" }),
    makeRow(columns, { description: "Transportation Charges", unit: "Client Scope", rate: "Client Scope" })
  ],
  financialConfig: {
    allowUnpricedProposal: false,
    discountLabel: "Discount",
    discountAmount: "",
    taxesEnabled: true,
    taxes: [{ label: "GST", ratePercent: "18" }]
  },
  productDescription: [
    "RGB LEDs (red, green and blue) form full-colour pixels arranged into a module matrix.",
    "The module includes driver and input-buffer ICs and connects to the display control system to show video, images and text.",
    "The cabinet and modules can be combined horizontally and vertically to construct different screen sizes.",
    "The supplier describes high contrast, uniform light output, and constant-current driving.",
    "Modules can be installed, removed and serviced at individual LED or pixel level, subject to the manufacturer's service instructions."
  ],
  technicalSpecs: [],
  sections: [
    {
      id: "scope",
      title: "Scope of Application",
      kind: "text",
      enabled: true,
      order: 1,
      body:
        "This reference technical specification applies to the outdoor Q4-10S-MPRO-1921-2525 LED module. Parameters are reproduced from the supplied project quotation and must be verified against the manufacturer datasheet before issue.",
      entries: []
    },
    {
      id: "precautions",
      title: "Application Precautions",
      kind: "grouped",
      enabled: true,
      order: 2,
      entries: [],
      tableGroups: [
        {
          id: "environmental-precautions",
          title: "Environmental Precautions",
          rows: [
            {
              id: "temperature-requirements",
              label: "Temperature Requirements",
              description:
                "Storage temperature range: -10°C to 30°C; cooling is required above 30°C. Operating temperature: -20°C to 40°C; temperature control is required outside this range. The supplier specifies a maximum lamp surface temperature of 85°C during operation."
            },
            {
              id: "humidity-requirements",
              label: "Humidity Requirements",
              description:
                "Storage humidity range: 10%RH to 60%RH. If humidity exceeds 60%RH, dehumidification is required. Working humidity range: 10%RH to 90%RH."
            },
            {
              id: "corrosive-gas-resistance",
              label: "Corrosive gas resistance",
              description:
                "Corrosive gases containing salt or acid can cause corrosion of electronic components, crystal leakage and other phenomena."
            },
            {
              id: "grounding-lightning",
              label: "Grounding / lightning precautions",
              description: "The screen metalwork, power supply enclosure and cabinet must be properly grounded. The supplier sheet specifies grounding resistance of 10 ohms or less and precautions against electrostatic damage and electric leakage."
            }
          ]
        },
        {
          id: "installation-precautions",
          title: "Installation Precautions",
          rows: [
            {
              id: "static-protection",
              label: "Static Protection",
              description:
                "Installers must wear antistatic wristbands and gloves, and all tools must be strictly grounded during assembly."
            },
            {
              id: "screen-waterproof",
              label: "Screen Waterproof",
              description:
                "After the whole screen is installed, ensure the screen does not enter water and that water cannot flow back into the cabinet."
            },
            {
              id: "magnetic-installation",
              label: "Outdoor magnetic installation warning",
              description: "The supplier does not recommend magnetic-only outdoor installation: rain or snow can enter, assembly flatness may be affected, and modules may deform in extremely cold weather."
            },
            {
              id: "batch-control",
              label: "Product batch number control",
              description: "Do not mix production batches in one screen without supplier approval; visible colour variations may result."
            },
            {
              id: "power-wiring",
              label: "Power wiring",
              description: "Do not connect the module directly to 220 V. Maintain correct DC power polarity and ensure terminals are secure before energising."
            },
            {
              id: "transport-handling",
              label: "Disassembly and transportation",
              description: "Do not drop, push, squeeze or press modules, to avoid damage to the display."
            },
            {
              id: "mounting-torque",
              label: "Mounting torque control",
              description: "Tighten power terminal screws to avoid overheating. The reference sheet specifies M4 screw torque 6.0–8.0 kgf·cm and M3 screw torque 4.0–6.0 kgf·cm."
            },
            {
              id: "play-control",
              label: "Play control",
              description: "Avoid displaying static text or still images for long periods; use moving content to reduce differential LED ageing."
            },
            {
              id: "no-live-work",
              label: "Prohibition of live work",
              description: "Disconnect main input power before assembling modules, power connectors or signal cables."
            },
            {
              id: "environmental-inspection",
              label: "Environmental inspection",
              description: "Monitor temperature and humidity on site and inspect the screen for moisture or water after heavy rain."
            },
            {
              id: "post-installation-construction",
              label: "Avoid construction around the installed screen",
              description: "Protect the installed display from welding, cutting operations, heavy dust and high-current construction equipment."
            }
          ]
        }
      ]
    },
    {
      id: "product-specification",
      title: "Product Specification",
      kind: "product-description",
      enabled: true,
      order: 3,
      entries: []
    },
    {
      id: "module-pictures",
      title: "Module Pictures",
      kind: "product-images",
      enabled: true,
      order: 4,
      entries: []
    },
    {
      id: "technical-specification",
      title: "Technical Specification",
      kind: "specifications",
      enabled: true,
      order: 5,
      entries: [],
      specGroups: defaultSpecificationGroups()
    },
    {
      id: "terms",
      title: "Terms & Conditions",
      kind: "text",
      enabled: true,
      order: 6,
      entries: [
        "50% advance along with purchase order.",
        "Balance payment before dispatch.",
        "Delivery time: 2 to 3 weeks.",
        "Warranty: 1+2 years; first year full warranty, with parts charged thereafter.",
        "AMC: 10% yearly on-screen value.",
        "Screen fabrication, scaffolding, composite paneling, crane, labour and civil work are additional costs borne by the customer.",
        "Client is responsible for permissions and site beautification before fabrication.",
        "Electrical point, Cat6 cable junction box and MCB near the display are in the customer's scope."
      ]
    }
  ],
  productImages: [],
  signatureDataUrl: DEFAULT_SIGNATURE_SELECTION,
  closingStatement:
    "We hope you will find our offer competitive and in line with your requirements. Please feel free to contact us for clarifications.",
  version: 1,
  updatedAt: now()
});

export const initialState = (): AppState => ({
  schemaVersion: 3,
  role: "admin",
  signedIn: false,
  company: {
    displayName: "Alpha Numeric Innovations",
    legalName: "Alpha Numeric Innovations Private Limited",
    address: "320, East Avenue, Fifth Floor, Ayyappa Society Main Rd, near YSR Statue, Madhapur, Hyderabad, Telangana 500081",
    website: "www.anipjgroup.com",
    email: "alphanumericinnovations@gmail.com",
    phone: "",
    currency: "INR",
    quotePrefix: "ANI/QTN",
    nextQuoteNumber: 2,
    defaultTerms: ["50% advance along with purchase order.", "Balance payment before dispatch."],
    signatoryName: "Authorized Signatory",
    signatoryDesignation: "",
    timezone: "Asia/Kolkata"
  },
  customers: seedCustomers(),
  quotations: [makeQuotation()],
  ui: {
    hiddenEditorPanels: []
  }
});
