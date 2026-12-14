
import {
  useAuth,
} from "../../../b2bSession";

import { Pencil } from "lucide-react";

import {

  useMemo,

  useEffect,

  useRef,

  useState,

  type ChangeEvent,
  type CSSProperties,

} from "react";



import PdfImportModal from "../components/PdfImportModal";

import FullQuotationImportModal from "../components/FullQuotationImportModal";
import type { FullQuotationExtractedData } from "../api/fullPdfImport";

import ProductEditor from "../components/ProductEditor";

import PdfQuotationPreview from "../components/QuotationPreview";

import TermsEditor from "../components/TermsEditor";
import {
  apiUrl,
  generalFetch,
} from "../utils/apiBase";
import {
  createQuotation,
  deleteQuotation,
  getQuotation,
  listQuotations,
  updateQuotation,
  type QuotationSaveStatus,
  type QuotationSummary,
} from "../utils/api";



import type {
  ProductLine,
  QuotationAbstractLine,
  QuotationColumn,
  QuotationData,
  QuotationTerm,
  QuotationTheme,
} from "../types/quotation";



import type {

  TemplateId,

} from "../types/template";

import {
  createDefaultTerms,
} from "../constants/defaultTerms";
import {
  lineBase,
  normalizeLegacyCostPairs,
} from "../utils/calculations";





interface Props {

  selectedTemplate: TemplateId;



  onTemplateChange: (

    id: TemplateId,

  ) => void;



  onBack: () => void;

  isAdmin?: boolean;
  hideSavedQuotationsButton?: boolean;

  startInSavedQuotations?: boolean;

}


type EditorPage =

  | "first"

  | "products"

  | "terms";





/* =========================================================

   DATE HELPERS

========================================================= */



const formatDateInput = (

  date: Date,

) => {

  const year =

    date.getFullYear();



  const month = String(

    date.getMonth() + 1,

  ).padStart(

    2,

    "0",

  );



  const day = String(

    date.getDate(),

  ).padStart(

    2,

    "0",

  );



  return `${year}-${month}-${day}`;

};





const today =

  formatDateInput(

    new Date(),

  );





const getFutureDate = (

  days: number,

) => {

  const date =

    new Date();



  date.setDate(

    date.getDate() +

      days,

  );



  return formatDateInput(

    date,

  );

};





const getPartLetterLabel = (
  index: number,
) => {
  let value =
    Math.max(0, index);

  let label = "";

  do {
    label =
      String.fromCharCode(
        65 +
          (value % 26),
      ) +
      label;

    value =
      Math.floor(
        value / 26,
      ) - 1;
  } while (value >= 0);

  return `PART ${label}`;
};



/* =========================================================

   DEFAULT COLUMNS

========================================================= */



const DEFAULT_COLUMNS:

  QuotationColumn[] = [

    {

      id: "serial",

      label: "S.No",

      kind: "serial",

      visible: true,

    },



    {

      id: "image",

      label: "Image",

      kind: "image",

      visible: true,

    },



    {

      id: "description",

      label: "Description",

      kind: "description",

      visible: true,

    },



    {

      id: "unit",

      label: "Unit",

      kind: "unit",

      visible: true,

    },



    {

      id: "quantity",

      label: "Qty",

      kind: "quantity",

      visible: true,

    },



    {

      id: "unitPrice",

      label: "Rate",

      kind: "unitPrice",

      visible: true,

    },



    {

      id: "gstRate",

      label: "GST",

      kind: "gstRate",

      visible: true,

    },



    {

      id: "amount",

      label: "Amount",

      kind: "amount",

      visible: true,

    },

  ];





/* =========================================================

   TEMPLATE THEMES



   Quotation itself is black / white.

========================================================= */



const TEMPLATE_THEMES:

  Record<

    TemplateId,

    QuotationTheme

  > = {

    classic: {

      primaryColor:

        "#111111",



      secondaryColor:

        "#f5f5f5",

    },



    corporate: {

      primaryColor:

        "#111111",



      secondaryColor:

        "#f5f5f5",

    },



    modern: {

      primaryColor:

        "#111111",



      secondaryColor:

        "#f5f5f5",

    },



    compact: {

      primaryColor:

        "#111111",



      secondaryColor:

        "#f5f5f5",

    },

  };





/* =========================================================
   SELECTABLE TERMS
========================================================= */

const termsToLegacyText = (
  terms: QuotationTerm[],
) =>
  terms
    .filter(
      (term) =>
        term.selected &&
        term.text.trim(),
    )
    .map(
      (term, index) =>
        `${index + 1}. ${term.text.trim()}`,
    )
    .join("\n\n");


/* =========================================================

   SAMPLE DATA

========================================================= */



/* =========================================================

   EMPTY DATA

========================================================= */



const FIXED_COMPANY_NAME = "ALPHANUMERIC INNOVATIONS PRIVATE LIMITED";
const FIXED_COMPANY_ADDRESS =
  "320, East Avenue, Fifth Floor, Ayyappa Society Main Rd, near YSR Statue, Madhapur, Hyderabad, Telangana 500081";
const FIXED_COMPANY_EMAIL = "sales@aniplgroup.com";
const FIXED_COMPANY_WEBSITE = "www.alphanumericinnovations.com";
const DEFAULT_BOQ_HEADING = "Products BOQ";
const DEFAULT_COMPANY_FOOTER_ADDRESS =
  "East Avenue, Ayyappa Society Rd, Madhapur, Hyderabad | www.alphanumericinnovations.com | sales@aniplgroup.com";

const createEmptyData = (

  templateId: TemplateId,

): QuotationData => ({

  templateId,

  boqHeading: DEFAULT_BOQ_HEADING,



  theme:

    TEMPLATE_THEMES[

      templateId

    ],



  columns:

    DEFAULT_COLUMNS.map(

      (column) => ({

        ...column,

      }),

    ),



  company: {

    name:

      FIXED_COMPANY_NAME,



    address: FIXED_COMPANY_ADDRESS,



    phone: "",



    email:

      FIXED_COMPANY_EMAIL,



    gstNo: "",



    website:

      FIXED_COMPANY_WEBSITE,



    logoDataUrl: "",



    footerLine1:

      FIXED_COMPANY_NAME,



    footerLine2: DEFAULT_COMPANY_FOOTER_ADDRESS,

    signatureImageDataUrl: "",

    accountName: "ALPHANUMERIC INNOVATIONS PVT LTD",

    accountDetails: "50200123600412",

    ifscCode: "HDFC0009607",

    bankName: "Hitech City-3",

  },



  customer: {

    name: "",



    company: "",



    address: "",



    phone: "",



    email: "",



    gstNo: "",

  },



  quote: {

    quoteNumber: "",



    quoteDate:

      today,



    validUntil:

      getFutureDate(

        30,

      ),



    reference: "",



    siteLocation: "",



    projectName: "",



    mepDetails: "",



    quoteDetails: "",

  },



  project: {

    panel: "",



    projectType: "",



    cabinet: "",



    module: "",



    screenSize: "",



    moduleSize: "",



    height: "",



    width: "",



    quantity: "",



    moduleDot: "",

  },



  abstractColumns: [
    { id: "serial", label: "S.No", visible: true },
    { id: "parts", label: "Parts", visible: true },
    { id: "description", label: "Description", visible: true },
    { id: "price", label: "Price", visible: true },
  ],
  abstractItems: [

    {

      id:

        crypto.randomUUID(),



      description: "",



      price: 0,

    },

  ],



  gstEnabled: false,

  products: [

    {

      id:

        crypto.randomUUID(),



      imageDataUrl: "",



      description: "",



      unit:

        "Nos",



      quantity:

        1,



      unitPrice:

        0,



      gstRate:

        0,



      customValues: {},

    },

  ],



  notes: "",



  terms:
    createDefaultTerms(),

  // Clear All restores the standard 9 selectable terms.
  termsAndConditions:
    termsToLegacyText(
      createDefaultTerms(),
    ),

});





/* =========================================================

   PDF DOWNLOAD

========================================================= */



const downloadQuotationPdf =

  async (

    data: QuotationData,

  ) => {

    const response =

      await generalFetch(

        apiUrl("/api/quotation/pdf"),

        {

          method:

            "POST",



          headers: {

            "Content-Type":

              "application/json",

          },



          body:

            JSON.stringify(

              data,

            ),

        },

      );



    if (!response.ok) {

      let message =

        "Unable to generate quotation PDF.";



      try {

        const payload =

          await response.json();



        if (

          payload &&

          typeof payload ===

            "object" &&

          "detail" in payload

        ) {

          message =

            String(

              (

                payload as {

                  detail?: unknown;

                }

              ).detail ??

                message,

            );

        }

      } catch {

        // Keep default error.

      }



      throw new Error(

        message,

      );

    }



    const blob =

      await response.blob();



    const disposition =

      response.headers.get(

        "content-disposition",

      );



    let filename =

      "quotation.pdf";



    if (disposition) {

      const utfMatch =

        disposition.match(

          /filename\*=UTF-8''([^;]+)/i,

        );



      const normalMatch =

        disposition.match(

          /filename="?([^"]+)"?/i,

        );



      if (utfMatch?.[1]) {

        filename =

          decodeURIComponent(

            utfMatch[1],

          );

      } else if (

        normalMatch?.[1]

      ) {

        filename =

          normalMatch[1]

            .trim()

            .replace(

              /;$/,

              "",

            );

      }

    }



    const url =

      URL.createObjectURL(

        blob,

      );



    const link =

      document.createElement(

        "a",

      );



    link.href =

      url;



    
    // Use the actual quotation number for the PDF filename.
    const quotationName =
      data.quote?.quoteNumber?.trim() ||
      data.quote?.projectName?.trim();

    if (quotationName) {
      const safeName = quotationName
        .replace(/[\\/:*?"<>|\u0000-\u001F\u007F]/g, "-")
        .replace(/\s+/g, " ")
        .replace(/^[. ]+|[. ]+$/g, "")
        .slice(0, 150);

      if (safeName) {
        filename = `${safeName}.pdf`;
      }
    }

    link.download = filename;




    document.body.appendChild(

      link,

    );



    link.click();



    link.remove();



    URL.revokeObjectURL(

      url,

    );

  };





/* =========================================================

   FIELD WRAPPER

========================================================= */



interface FieldProps {

  label: string;

  children:

    React.ReactNode;

  wide?: boolean;

}





function Field({

  label,

  children,

  wide = false,

}: FieldProps) {

  return (

    <label

      className={

        wide

          ? "field field--wide"

          : "field"

      }

    >

      <span>

        {label}

      </span>



      {children}

    </label>

  );

}





/* =========================================================

   SECTION WRAPPER

========================================================= */



interface SectionProps {

  title: string;

  description?: string;

  children:

    React.ReactNode;

}





function Section({

  title,

  description,

  children,

}: SectionProps) {

  return (

    <section className="form-section">

      <div className="form-section__heading">

        <h2>

          {title}

        </h2>



        {description ? (

          <p>

            {description}

          </p>

        ) : null}

      </div>



      {children}

    </section>

  );

}





/* =========================================================

   COMPONENT

========================================================= */



const resolveProductPartId = (
  product: ProductLine,
  abstractItems: QuotationAbstractLine[],
) => {
  const requested =
    product.abstractItemId?.trim() ||
    "";

  if (
    requested &&
    abstractItems.some(
      (item) =>
        item.id === requested,
    )
  ) {
    return requested;
  }

  return (
    abstractItems[0]?.id ||
    ""
  );
};

const abstractPartAmount = (
  data: Pick<
    QuotationData,
    | "abstractItems"
    | "products"
    | "columns"
    | "partColumns"
    | "includeRateInAmount"
    | "partIncludeRateInAmount"
  >,
  itemId: string,
) => {
  const products = data.products.filter(
    product => resolveProductPartId(product, data.abstractItems) === itemId,
  );
  const costColumns = normalizeLegacyCostPairs(
    data.partColumns?.[itemId] ?? data.columns,
  );
  const columns = costColumns.columns;
  const includeRateInAmount = costColumns.migrated
    ? false
    : data.partIncludeRateInAmount?.[itemId] ??
      data.includeRateInAmount ??
      true;
  return products.reduce(
    (total, product) =>
      total + lineBase(product, columns, includeRateInAmount),
    0,
  );
};

const hasManualAbstractPrice = (item: QuotationAbstractLine) =>
  item.priceIsManual === true ||
  (item.priceIsManual === undefined && Number(item.price ?? 0) > 0);


const formatServerDateTime = (
  value: string,
): string => {
  if (!value) {
    return "—";
  }

  /*
   * SQLite may return UTC timestamps without a timezone suffix.
   * When no timezone is present, treat the value as UTC by
   * appending "Z". The browser will then display it in the
   * user's local timezone.
   */
  const hasTimezone =
    /(?:Z|[+-]\d{2}:\d{2})$/i.test(
      value,
    );

  const normalized =
    hasTimezone
      ? value
      : `${value}Z`;

  const date =
    new Date(
      normalized,
    );

  if (
    Number.isNaN(
      date.getTime(),
    )
  ) {
    return value;
  }

  return date.toLocaleString(
    "en-IN",
    {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: true,
    },
  );
};



// Preserve the same normalization used by the existing quotation editor.
const normalizeQuotationForSave = (value: QuotationData): QuotationData => {
  const products = Array.isArray(value.products) ? value.products : [];
  const columns = Array.isArray(value.columns) ? value.columns : [];
  const partColumns = value.partColumns && typeof value.partColumns === "object"
    ? value.partColumns
    : {};
  const partIncludeRateInAmount =
    value.partIncludeRateInAmount && typeof value.partIncludeRateInAmount === "object"
      ? value.partIncludeRateInAmount
      : {};
  const abstractItems = Array.isArray(value.abstractItems) ? value.abstractItems : [];
  const calculationData = {
    abstractItems,
    products,
    columns,
    partColumns,
    includeRateInAmount: value.includeRateInAmount ?? true,
    partIncludeRateInAmount,
  };
  const synchronizedAbstractItems = abstractItems.map(item => {
    if (hasManualAbstractPrice(item)) {
      return item.priceIsManual === true
        ? item
        : { ...item, priceIsManual: true };
    }
    return {
      ...item,
      price: abstractPartAmount(calculationData, item.id),
      priceIsManual: false,
    };
  });

  return {
    ...value,
    boqHeading: value.boqHeading?.trim() || DEFAULT_BOQ_HEADING,
    company: {
      ...value.company,
      name: FIXED_COMPANY_NAME,
      address: FIXED_COMPANY_ADDRESS,
      email: FIXED_COMPANY_EMAIL,
      website: FIXED_COMPANY_WEBSITE,
      footerLine1: FIXED_COMPANY_NAME,
      footerLine2: value.company.footerLine2?.trim()
        ? value.company.footerLine2
        : DEFAULT_COMPANY_FOOTER_ADDRESS,
    },
    products,
    columns,
    partColumns,
    includeRateInAmount: calculationData.includeRateInAmount,
    partIncludeRateInAmount,
    abstractItems: synchronizedAbstractItems,
    abstractColumns: (() => {
    const defaults = [
      { id: "serial", label: "S.No", visible: true },
      { id: "parts", label: "Parts", visible: true },
      { id: "description", label: "Description", visible: true },
      { id: "price", label: "Price", visible: true },
    ];
    const supplied = Array.isArray(value.abstractColumns) ? value.abstractColumns : [];
    const existing = new Map(supplied.map(column => [column.id, column]));
    const columns = [
      ...defaults.map(column => ({ ...column, ...(existing.get(column.id) ?? {}) })),
      ...supplied.filter(column => !defaults.some(base => base.id === column.id)),
    ].map(column => ({ ...column, visible: column.visible !== false }));
    return columns.some(column => column.visible)
      ? columns
      : columns.map((column, index) => index === 0 ? { ...column, visible: true } : column);
    })(),
    terms: Array.isArray(value.terms) ? value.terms : createDefaultTerms(),
  };
};

export default function QuotationBuilder({

  selectedTemplate,

  onTemplateChange,
  isAdmin = false,
  hideSavedQuotationsButton = false,

  startInSavedQuotations = false,

}: Props) {

  const {
    getToken,
    isLoaded:
      isAuthLoaded,
    isSignedIn,
  } = useAuth();


  const getRequiredQuotationToken =
    async () => {

      if (!isAuthLoaded) {
        throw new Error(
          "Authentication is still loading. Please try again.",
        );
      }


      if (!isSignedIn) {
        throw new Error(
          "Authentication required. Please sign in again.",
        );
      }


      const token =
        await getToken();


      if (!token) {
        throw new Error(
          "Unable to get the B2B session token. Please sign in again.",
        );
      }


      return token;
    };


  const [

    data,

    setData,

  ] =

    useState<QuotationData>(

      () =>

        createEmptyData(

          selectedTemplate,

        ),

    );



  const [

    downloading,

    setDownloading,

  ] =

    useState(false);



  const [

    error,

    setError,

  ] =

    useState("");



  const [

    showPreview,

    setShowPreview,

  ] =

    useState(false);



  const [

    activeEditorPage,

    setActiveEditorPage,

  ] =

    useState<EditorPage>(

      "first",

    );



  const [

    showPdfImport,

    setShowPdfImport,

  ] =

    useState(false);



  const [

    pdfImportPartId,

    setPdfImportPartId,

  ] =

    useState<string | null>(

      null,

    );


  const [

    showFullPdfImport,

    setShowFullPdfImport,

  ] =

    useState(false);


  const [

    savedQuotationId,

    setSavedQuotationId,

  ] = useState<number | null>(

    null,

  );


  const [

    savedQuotationStatus,

    setSavedQuotationStatus,

  ] = useState<QuotationSaveStatus | null>(

    null,

  );


  const [

    savingStatus,

    setSavingStatus,

  ] = useState<QuotationSaveStatus | null>(

    null,

  );


  const [

    saveMessage,

    setSaveMessage,

  ] = useState("");


  const [

    showSavedQuotations,

    setShowSavedQuotations,

  ] = useState(startInSavedQuotations);


  const [

    savedQuotations,

    setSavedQuotations,

  ] = useState<QuotationSummary[]>(

    [],

  );


  const [

    loadingSavedQuotations,

    setLoadingSavedQuotations,

  ] = useState(false);


  const [

    savedQuotationSearch,

    setSavedQuotationSearch,

  ] = useState("");


  const [

    savedQuotationFilter,

    setSavedQuotationFilter,

  ] = useState<

    "ALL" |

    QuotationSaveStatus

  >("ALL");





  const currentData = useMemo(
    () => normalizeQuotationForSave(data),
    [data],
  );
  const [isEditingBoqHeading, setIsEditingBoqHeading] = useState(false);
  const [boqHeadingDraft, setBoqHeadingDraft] = useState(DEFAULT_BOQ_HEADING);

  const startEditingBoqHeading = () => {
    setBoqHeadingDraft(
      currentData.boqHeading?.trim() || DEFAULT_BOQ_HEADING,
    );
    setIsEditingBoqHeading(true);
  };

  const saveBoqHeading = () => {
    setData((previous) => ({
      ...previous,
      boqHeading: boqHeadingDraft.trim() || DEFAULT_BOQ_HEADING,
    }));
    setIsEditingBoqHeading(false);
  };

  const restoreDefaultBoqHeading = () => {
    setBoqHeadingDraft(DEFAULT_BOQ_HEADING);
    setData((previous) => ({
      ...previous,
      boqHeading: DEFAULT_BOQ_HEADING,
    }));
    setIsEditingBoqHeading(false);
  };

  // A single request queue is shared by automatic and manual saving.
  // IDs and status are held in refs so simultaneous requests cannot create duplicates.
  const quotationIdRef = useRef<number | null>(null);
  const quotationStatusRef = useRef<QuotationSaveStatus | null>(null);
  const latestDataRef = useRef(currentData);
  latestDataRef.current = currentData;
  const latestFingerprint = JSON.stringify(currentData);
  const savedFingerprintRef = useRef(latestFingerprint);
  const sessionRef = useRef(0);
  const saveQueueRef = useRef<Promise<void>>(Promise.resolve());
  const autosaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [autosaveState, setAutosaveState] = useState<
    "idle" | "pending" | "saving" | "saved" | "error"
  >("idle");

  const cancelAutosaveTimer = () => {
    if (autosaveTimerRef.current !== null) {
      clearTimeout(autosaveTimerRef.current);
      autosaveTimerRef.current = null;
    }
  };

  // Clear All, import-as-new, and opening another record must break the
  // association with any pending network response for the previous document.
  const resetAutosaveSession = (
    nextData: QuotationData,
    quotationId: number | null,
    status: QuotationSaveStatus | null,
    treatAsUnsaved = false,
  ) => {
    cancelAutosaveTimer();
    sessionRef.current += 1;
    quotationIdRef.current = quotationId;
    quotationStatusRef.current = status;
    setSavingStatus(null);
    savedFingerprintRef.current = treatAsUnsaved
      ? JSON.stringify(normalizeQuotationForSave(createEmptyData(selectedTemplate)))
      : JSON.stringify(normalizeQuotationForSave(nextData));
    setAutosaveState(treatAsUnsaved ? "pending" : "idle");
  };

  // The queue serializes writes (including first POST), retaining the
  // existing draft/SAVED status unless the user explicitly chooses Save.
  const persistQuotation = (
    requestedStatus?: QuotationSaveStatus,
    automatic = false,
  ): Promise<void> => {
    cancelAutosaveTimer();
    const requestedSession = sessionRef.current;
    const run = async () => {
      if (sessionRef.current !== requestedSession) return;
      const snapshot = latestDataRef.current;
      const fingerprint = JSON.stringify(snapshot);
      const recordId = quotationIdRef.current;
      const status = requestedStatus ?? quotationStatusRef.current ?? "DRAFT";
      if (automatic && fingerprint === savedFingerprintRef.current) {
        setAutosaveState("saved");
        return;
      }
      setAutosaveState("saving");
      setSavingStatus(status);
      try {
        const token = await getRequiredQuotationToken();
        if (sessionRef.current !== requestedSession) return;
        const options = { status, data: snapshot };
        const saved = recordId === null
          ? await createQuotation(options, token)
          : await updateQuotation(recordId, options, token);
        if (sessionRef.current !== requestedSession) return;
        quotationIdRef.current = saved.id;
        quotationStatusRef.current = saved.status;
        savedFingerprintRef.current = fingerprint;
        setSavedQuotationId(saved.id);
        setSavedQuotationStatus(saved.status);
        setAutosaveState(
          JSON.stringify(latestDataRef.current) === fingerprint ? "saved" : "pending",
        );
        setError("");
        if (!automatic) {
          setSaveMessage(status === "DRAFT"
            ? `Draft saved successfully. Record #${saved.id}.`
            : `Quotation saved successfully. Record #${saved.id}.`);
        }
      } catch (err) {
        if (sessionRef.current === requestedSession) {
          const message = err instanceof Error ? err.message : "Unable to autosave quotation.";
          setAutosaveState("error");
          setError(message);
        }
      } finally {
        if (sessionRef.current === requestedSession) setSavingStatus(null);
      }
    };
    const queued = saveQueueRef.current.then(run, run);
    saveQueueRef.current = queued;
    return queued;
  };

  useEffect(() => {
    if (!isAuthLoaded || !isSignedIn || showSavedQuotations) return;
    if (latestFingerprint === savedFingerprintRef.current) {
      setAutosaveState((previous) => previous === "error" ? "saved" : previous);
      return;
    }
    setAutosaveState("pending");
    const session = sessionRef.current;
    const timer = setTimeout(() => {
      if (sessionRef.current === session) void persistQuotation(undefined, true);
    }, 1800);
    autosaveTimerRef.current = timer;
    return () => clearTimeout(timer);
    // Only reschedule when the document changes; use refs for current auth/save state.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latestFingerprint, isAuthLoaded, isSignedIn, showSavedQuotations]);

  useEffect(() => () => cancelAutosaveTimer(), []);

  const pdfData =

    useMemo<QuotationData>(

      () => ({

        ...currentData,

        products:

          currentData.products.filter(

            (product) =>

              product.description

                .trim(),

          ),

        // Part associations must remain intact, including unnamed parts.
        abstractItems: currentData.abstractItems,

      }),

      [

        currentData,

      ],

    );




  const hasCalculatedCostColumns = [
    ...normalizeLegacyCostPairs(currentData.columns).columns,
    ...Object.values(currentData.partColumns ?? {})
      .flatMap(columns => normalizeLegacyCostPairs(columns).columns),
  ].some(column => column.calculationType === "unitCostQty");

  const abstractItemAmount = (itemId: string) => {
    const item = currentData.abstractItems.find(candidate => candidate.id === itemId);
    if (!item) return 0;
    return hasManualAbstractPrice(item)
      ? Number(item.price ?? 0)
      : abstractPartAmount(currentData, itemId);
  };

  const abstractTotal =

    useMemo(

      () =>

        currentData

          .abstractItems

          .reduce(

            (

              total,

              item,

            ) =>

              total + abstractItemAmount(item.id),

            0,

          ),

      [currentData],

    );





  /* =======================================================

     PATCH HELPERS

  ======================================================= */



  const patchCompany = (

    patch: Partial<

      QuotationData[

        "company"

      ]

    >,

  ) => {

    setData(

      (previous) => {

        const nextCompany = {

          ...previous.company,

          ...patch,

        };



        /*

         * Keep the editable company fields and the actual

         * quotation footer synchronized.

         *

         * Direct edits to Footer Line 1 / Footer Line 2 are

         * still respected because those patches bypass the

         * automatic sync below.

         */

        if (

          "name" in patch &&

          !("footerLine1" in patch)

        ) {

          nextCompany.footerLine1 =

            patch.name ?? "";

        }



        const footerDetailChanged =

          "address" in patch ||

          "phone" in patch ||

          "website" in patch ||

          "email" in patch;



        if (

          footerDetailChanged &&

          !("footerLine2" in patch)

        ) {

          nextCompany.footerLine2 =

            [

              nextCompany.address,

              nextCompany.phone,

              nextCompany.website,

              nextCompany.email,

            ]

              .map(

                (value) =>

                  String(

                    value ?? "",

                  ).trim(),

              )

              .filter(Boolean)

              .join(" | ");

        }



        return {

          ...previous,



          company:

            nextCompany,

        };

      },

    );

  };





  const patchCustomer = (

    patch: Partial<

      QuotationData[

        "customer"

      ]

    >,

  ) => {

    setData(

      (previous) => ({

        ...previous,



        customer: {

          ...previous.customer,

          ...patch,

        },

      }),

    );

  };





  const patchQuote = (

    patch: Partial<

      QuotationData[

        "quote"

      ]

    >,

  ) => {

    setData(

      (previous) => ({

        ...previous,



        quote: {

          ...previous.quote,

          ...patch,

        },

      }),

    );

  };





  /* =======================================================

     TEMPLATE

  ======================================================= */



  const handleTemplateChange = (

    templateId:

      TemplateId,

  ) => {

    onTemplateChange(

      templateId,

    );



    setData(

      (previous) => ({

        ...previous,



        templateId,



        theme:

          TEMPLATE_THEMES[

            templateId

          ],

      }),

    );

  };





  /* =======================================================

     ABSTRACT

  ======================================================= */



  const updateAbstractItem = (

    id: string,



    patch:

      Partial<

        QuotationAbstractLine

      >,

  ) => {

    setData(

      (previous) => ({

        ...previous,



        abstractItems:

          previous.abstractItems.map(

            (item) =>

              item.id === id

                ? {

                    ...item,

                    ...patch,

                  }

                : item,

          ),

      }),

    );

  };





  const addAbstractItem =

    () => {

      setData(

        (previous) => ({

          ...previous,



          abstractItems: [

            ...previous

              .abstractItems,



            {

              id:

                crypto.randomUUID(),



              description:

                "",



              price:

                0,

            },

          ],

        }),

      );

    };





  const removeAbstractItem = (

    id: string,

  ) => {

    setData(

      (previous) => {

        const remaining =

          previous

            .abstractItems

            .filter(

              (item) =>

                item.id !==

                id,

            );



        const nextAbstractItems =

          remaining.length >

          0

            ? remaining

            : [

                {

                  id:

                    crypto.randomUUID(),



                  description:

                    "",



                  price:

                    0,

                },

              ];



        const fallbackPartId =

          nextAbstractItems[0]

            .id;



        const nextProducts =

          previous.products.map(

            (product) => {

              const currentPartId =

                resolveProductPartId(

                  product,

                  previous.abstractItems,

                );



              if (

                currentPartId !==

                id

              ) {

                return product;

              }



              return {

                ...product,



                abstractItemId:

                  fallbackPartId,

              };

            },

          );



        return {

          ...previous,



          abstractItems:

            nextAbstractItems,



          products:

            nextProducts,

        };

      },

    );

  };



  /* =======================================================

     DIGITAL SIGNATURE

  ======================================================= */



  const handleSignatureUpload = (

    event:

      ChangeEvent<HTMLInputElement>,

  ) => {

    const file =

      event.target

        .files?.[0];



    if (!file) {

      return;

    }



    const allowedTypes = [

      "image/png",

      "image/jpeg",

      "image/webp",

    ];



    if (

      !allowedTypes.includes(

        file.type,

      )

    ) {

      setError(

        "Signature must be PNG, JPEG or WebP.",

      );



      event.target.value =

        "";



      return;

    }



    const maxSize =

      2 *

      1024 *

      1024;



    if (

      file.size >

      maxSize

    ) {

      setError(

        "Signature image must be smaller than 2 MB.",

      );



      event.target.value =

        "";



      return;

    }



    const reader =

      new FileReader();



    reader.onload =

      () => {

        const value =

          typeof reader.result ===

          "string"

            ? reader.result

            : "";



        patchCompany({

          signatureImageDataUrl:

            value,

        });



        setError("");

      };



    reader.onerror =

      () => {

        setError(

          "Unable to read the selected signature image.",

        );

      };



    reader.readAsDataURL(

      file,

    );

  };




  /* =======================================================

     PDF PRODUCT IMPORT

  ======================================================= */



  const handlePdfProductsImport = (

    products:

      ProductLine[],



    mode:

      | "replace"

      | "append",

  ) => {

    if (

      !Array.isArray(

        products,

      ) ||

      products.length ===

        0

    ) {

      setError(

        "No products were available to import.",

      );



      return;

    }



    setData(

      (previous) => {

        const abstractItems =

          Array.isArray(

            previous.abstractItems,

          )

            ? previous.abstractItems

            : [];



        const targetPartId =

          pdfImportPartId ||

          abstractItems[0]?.id ||

          "";



        if (!targetPartId) {

          setError(

            "Add an Abstract row before importing products.",

          );



          return previous;

        }



        const existingProducts =

          Array.isArray(

            previous.products,

          )

            ? previous.products

            : [];



        const importedProducts =

          products.map(

            (product) => ({

              ...product,



              id:

                product.id ||

                crypto.randomUUID(),



              abstractItemId:

                targetPartId,



              imageDataUrl:

                product.imageDataUrl ||

                "",



              description:

                product.description ||

                "",



              unit:

                product.unit ||

                "Nos",



              quantity:

                Number(

                  product.quantity ??

                    0,

                ),



              unitPrice:

                Number(

                  product.unitPrice ??

                    0,

                ),



              gstRate:

                Number(

                  product.gstRate ??

                    0,

                ),



              customValues:

                product.customValues ||

                {},

            }),

          );



        const productsOutsidePart =

          existingProducts.filter(

            (product) =>

              resolveProductPartId(

                product,

                abstractItems,

              ) !==

              targetPartId,

          );



        const productsInsidePart =

          existingProducts.filter(

            (product) =>

              resolveProductPartId(

                product,

                abstractItems,

              ) ===

              targetPartId,

          );



        const hasOnlyBlankProduct =

          productsInsidePart.length ===

            1 &&

          !productsInsidePart[0]

            .description

            .trim() &&

          Number(

            productsInsidePart[0]

              .unitPrice,

          ) === 0;



        const nextPartProducts =

          mode === "replace" ||

          hasOnlyBlankProduct

            ? importedProducts

            : [

                ...productsInsidePart,

                ...importedProducts,

              ];



        return {

          ...previous,



          products: [

            ...productsOutsidePart,

            ...nextPartProducts,

          ],

        };

      },

    );



    setShowPdfImport(

      false,

    );



    setPdfImportPartId(

      null,

    );



    setError("");

  };



  /* =======================================================

     FULL QUOTATION PDF IMPORT

     This is intentionally separate from the existing
     part-wise product PDF import.

  ======================================================= */


  const handleFullQuotationImport = (

    imported:
      FullQuotationExtractedData,

  ) => {

    setData(

      (previous) => {

        const importedCompany =
          imported.company ||
          {};


        const importedCustomer =
          imported.customer ||
          {};


        const importedQuote =
          imported.quote ||
          {};


        const importedProject =
          imported.project ||
          {};


        const nextAbstractItems =
          Array.isArray(
            imported.abstractItems,
          ) &&
          imported.abstractItems.length >
            0

            ? imported.abstractItems

            : previous.abstractItems;


        const nextProducts =
          Array.isArray(
            imported.products,
          ) &&
          imported.products.length >
            0

            ? imported.products

            : previous.products;


        const nextTerms =
          Array.isArray(
            imported.terms,
          ) &&
          imported.terms.length >
            0

            ? imported.terms

            : previous.terms;


        return {

          ...previous,


          /*
           * Preserve application-owned visual assets.
           * The visible company/bank text can come from PDF,
           * but an imported PDF should not erase the configured
           * logo or digital signature.
           */

          company: {

            ...previous.company,

            ...importedCompany,

            logoDataUrl:
              previous.company
                .logoDataUrl,

            signatureImageDataUrl:
              previous.company
                .signatureImageDataUrl,

          },


          customer: {

            ...previous.customer,

            ...importedCustomer,

          },


          quote: {

            ...previous.quote,

            ...importedQuote,

            validUntil:
              importedQuote
                .validUntil ||
              previous.quote
                .validUntil,

          },


          /*
           * Import project fields that are visibly present in the PDF
           * (for example PROJECT TYPE = VILLA) and preserve any editor
           * fields that the PDF does not contain.
           */

          project: {

            ...previous.project,

            ...Object.fromEntries(

              Object.entries(

                importedProject,

              ).filter(

                ([, value]) =>

                  String(

                    value ?? "",

                  ).trim() !== "",

              ),

            ),

          },


          abstractItems:
            nextAbstractItems,


          products:
            nextProducts,


          notes:
            imported.notes ||
            previous.notes,


          terms:
            nextTerms,


          termsAndConditions:
            imported
              .termsAndConditions ||
            previous
              .termsAndConditions,

        };

      },

    );


    /*
     * Full-PDF import starts a NEW editable quotation.
     * This prevents accidentally overwriting a quotation
     * record that happened to be open before the import.
     */

    // Imported content starts a separate draft, never overwrites the open record.
    resetAutosaveSession(createEmptyData(selectedTemplate), null, null, true);

    setSavedQuotationId(

      null,

    );


    setSavedQuotationStatus(

      null,

    );


    setSaveMessage(

      "Full quotation imported. Review the fields, then save it as a new quotation.",

    );


    setShowFullPdfImport(

      false,

    );


    setShowSavedQuotations(

      false,

    );


    setShowPreview(

      false,

    );


    setActiveEditorPage(

      "first",

    );


    setError(

      "",

    );

  };



  /* =======================================================
     SELECTABLE TERMS
  ======================================================= */

  const handleTermsChange = (
    terms: QuotationTerm[],
  ) => {
    setData(
      (previous) => ({
        ...previous,

        terms,

        /*
         * Keep the existing text field synchronized.
         * This means the current preview and FastAPI PDF
         * generator immediately receive only selected terms.
         */
        termsAndConditions:
          termsToLegacyText(
            terms,
          ),
      }),
    );

    setError("");
  };





  /* =======================================================

     SAMPLE / CLEAR

  ======================================================= */
  const handleClearAll =

    () => {

      const blank = createEmptyData(selectedTemplate);
      resetAutosaveSession(blank, null, null);
      setData(blank);


      setSavedQuotationId(

        null,

      );


      setSavedQuotationStatus(

        null,

      );


      setSaveMessage(

        "",

      );



      setError("");

    };





  /* =======================================================

     SAVED QUOTATIONS

  ======================================================= */


  const loadSavedQuotations =

    async () => {

      setLoadingSavedQuotations(

        true,

      );


      setError(

        "",

      );


      try {

        const token =

          await getRequiredQuotationToken();


        const result =

          await listQuotations(

            {

              limit: 500,

            },

            token,

          );


        setSavedQuotations(

          result.items,

        );

      } catch (err) {

        setError(

          err instanceof Error

            ? err.message

            : "Unable to load saved quotations.",

        );

      } finally {

        setLoadingSavedQuotations(

          false,

        );

      }

    };


  // When opened from the dashboard sidebar, fetch saved quotations
  // automatically once the B2B session is ready.
  useEffect(() => {
    if (!startInSavedQuotations || !isAuthLoaded || !isSignedIn) return;
    let active = true;
    const loadInitialSavedQuotations = async () => {
      setLoadingSavedQuotations(true);
      try {
        const token = await getToken();
        if (!token) throw new Error("Unable to get the B2B session token.");
        const result = await listQuotations({ limit: 500 }, token);
        if (active) setSavedQuotations(result.items);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Unable to load saved quotations.");
      } finally {
        if (active) setLoadingSavedQuotations(false);
      }
    };
    void loadInitialSavedQuotations();
    return () => { active = false; };
  }, [startInSavedQuotations, isAuthLoaded, isSignedIn, getToken]);


  const handleOpenSavedQuotations =

    async () => {

      setShowPreview(

        false,

      );


      setShowSavedQuotations(

        true,

      );


      await loadSavedQuotations();

    };


  const loadSavedQuotationIntoEditor =

    async (

      quotationId: number,

      openPreview = false,

    ) => {

      setError(

        "",

      );


      try {

        const token =

          await getRequiredQuotationToken();


        const saved =

          await getQuotation(

            quotationId,

            token,

          );


        resetAutosaveSession(saved.data, saved.id, saved.status);

        setData(

          saved.data,

        );


        onTemplateChange(

          saved.data.templateId,

        );


        setSavedQuotationId(

          saved.id,

        );


        setSavedQuotationStatus(

          saved.status,

        );


        setSaveMessage(

          `Loaded quotation record #${saved.id}.`,

        );


        setShowSavedQuotations(

          false,

        );


        setShowPreview(

          openPreview,

        );

      } catch (err) {

        setError(

          err instanceof Error

            ? err.message

            : "Unable to open quotation.",

        );

      }

    };


  const handleDownloadSavedQuotation =

    async (

      quotationId: number,

    ) => {

      setError(

        "",

      );


      setDownloading(

        true,

      );


      try {

        const token =

          await getRequiredQuotationToken();


        const saved =

          await getQuotation(

            quotationId,

            token,

          );


        await downloadQuotationPdf(

          saved.data,

        );

      } catch (err) {

        setError(

          err instanceof Error

            ? err.message

            : "Unable to download quotation.",

        );

      } finally {

        setDownloading(

          false,

        );

      }

    };


  const handleDeleteSavedQuotation =

    async (

      quotationId: number,

    ) => {

      const confirmed =

        window.confirm(

          "Delete this saved quotation? This action cannot be undone.",

        );


      if (!confirmed) {

        return;

      }


      setError(

        "",

      );


      try {

        const token =

          await getRequiredQuotationToken();


        await deleteQuotation(

          quotationId,

          token,

        );


        if (

          savedQuotationId ===

          quotationId

        ) {

          setSavedQuotationId(

            null,

          );


          setSavedQuotationStatus(

            null,

          );


          setSaveMessage(

            "",

          );

        }


        await loadSavedQuotations();

      } catch (err) {

        setError(

          err instanceof Error

            ? err.message

            : "Unable to delete quotation.",

        );

      }

    };


  const filteredSavedQuotations =

    useMemo(

      () => {

        const search =

          savedQuotationSearch

            .trim()

            .toLowerCase();


        return savedQuotations

          .filter(

            (

              quotation,

            ) =>

              savedQuotationFilter ===

                "ALL" ||

              quotation.status ===

                savedQuotationFilter,

          )

          .filter(

            (

              quotation,

            ) => {

              if (!search) {

                return true;

              }


              return [

                quotation.quoteNumber,

                quotation.customerName,

                quotation.customerCompany,

                quotation.projectName,

              ]

                .join(" ")

                .toLowerCase()

                .includes(

                  search,

                );

            },

          );

      },

      [

        savedQuotations,

        savedQuotationSearch,

        savedQuotationFilter,

      ],

    );





  /* =======================================================

     SAVE / UPDATE

  ======================================================= */


  const handleSaveQuotation = async (status: QuotationSaveStatus) => {
    await persistQuotation(status, false);
  };


  /* =======================================================

     DOWNLOAD

  ======================================================= */



  const handleDownload =

    async () => {

      setError("");



      const validProducts =

        pdfData.products;



      if (

        validProducts.length ===

        0

      ) {

        setError(

          "Please add at least one product before downloading the PDF.",

        );



        return;

      }



      const validAbstractItems =

        pdfData.abstractItems;



      if (

        validAbstractItems

          .length === 0

      ) {

        setError(

          "Please add at least one abstract item.",

        );



        return;

      }



      const visibleColumns =

        currentData

          .columns

          .filter(

            (column) =>

              column.visible,

          );



      if (

        visibleColumns.length ===

        0

      ) {

        setError(

          "At least one item-detail column must be visible.",

        );



        return;

      }



      setDownloading(

        true,

      );



      try {

        await downloadQuotationPdf(

          pdfData,

        );

      } catch (err) {

        setError(

          err instanceof Error

            ? err.message

            : "Unable to download quotation PDF.",

        );

      } finally {

        setDownloading(

          false,

        );

      }

    };





  /* =======================================================

     PREVIEW SCREEN

  ======================================================= */



  if (

    showSavedQuotations

  ) {

    return (

      <>

        <header

          className="topbar builder-topbar"

        >

          <div

            className="brand-lockup"

          >

            <div

              className="brand-mark"

            >

              Q

            </div>


            <div>

              <strong

                className="brand-name"

              >

                Alphanumeric QuoteDesk
</strong>


              <span

                className="brand-subtitle"

              >

                Saved Quotations

              </span>

            </div>

          </div>


          <div

            className="builder-actions"

          >

            <button

              type="button"

              className="secondary-button"

              onClick={() =>

                void loadSavedQuotations()

              }

              disabled={

                loadingSavedQuotations

              }

            >

              {loadingSavedQuotations

                ? "Refreshing..."

                : "Refresh"}

            </button>


            <button

              type="button"

              className="primary-button"

              onClick={() =>

                setShowSavedQuotations(

                  false,

                )

              }

            >

              Back to Editor

            </button>

          </div>

        </header>


        {error ? (

          <div

            className="global-error"

          >

            {error}

          </div>

        ) : null}


        <main className="qd-saved-view"

          style={{

            maxWidth:

              "1440px",

            margin:

              "0 auto",

            padding:

              "28px",

          }}

        >

          <div

            style={{

              display:

                "flex",

              gap:

                "12px",

              alignItems:

                "center",

              justifyContent:

                "space-between",

              flexWrap:

                "wrap",

              marginBottom:

                "18px",

            }}

          >

            <div>

              <h1

                style={{

                  margin: 0,

                  fontSize:

                    "26px",

                  color:

                    "#0f172a",

                }}

              >

                Saved Quotations

              </h1>


              <p

                style={{

                  margin:

                    "6px 0 0",

                  color:

                    "#64748b",

                  fontSize:

                    "14px",

                }}

              >

                Open, edit, preview,

                download or delete

                saved quotations.

              </p>

            </div>


            <div

              style={{

                display:

                  "flex",

                gap:

                  "10px",

                flexWrap:

                  "wrap",

              }}

            >

              <input

                type="search"

                value={

                  savedQuotationSearch

                }

                placeholder="Search quotation, project or creator"

                onChange={(

                  event,

                ) =>

                  setSavedQuotationSearch(

                    event.target

                      .value,

                  )

                }

                style={{

                  width:

                    "310px",

                  maxWidth:

                    "100%",

                  padding:

                    "10px 12px",

                  border:

                    "1px solid #cbd5e1",

                  background:

                    "#ffffff",

                }}

              />


              <select

                value={

                  savedQuotationFilter

                }

                onChange={(

                  event,

                ) =>

                  setSavedQuotationFilter(

                    event.target

                      .value as

                      | "ALL"

                      | QuotationSaveStatus,

                  )

                }

                style={{

                  padding:

                    "10px 12px",

                  border:

                    "1px solid #cbd5e1",

                  background:

                    "#ffffff",

                }}

              >

                <option

                  value="ALL"

                >

                  All Statuses

                </option>

                <option

                  value="DRAFT"

                >

                  Draft

                </option>

                <option

                  value="SAVED"

                >

                  Saved

                </option>

              </select>

            </div>

          </div>


          <div

            style={{

              border:

                "1px solid #e2e8f0",

              background:

                "#ffffff",

              overflowX:

                "auto",

            }}

          >

            <table

              style={{

                width:

                  "100%",

                borderCollapse:

                  "collapse",

                minWidth:

                  "1020px",

              }}

            >

              <thead>

                <tr

                  style={{

                    background:

                      "#f8fafc",

                    borderBottom:

                      "1px solid #e2e8f0",

                  }}

                >

                  {[

                    "Quote No.",

                    "Project",

                    "Created By",

                    "Date",

                    "Status",

                    "Last Updated",

                    "Actions",

                  ].map(

                    (

                      heading,

                    ) => (

                      <th

                        key={

                          heading

                        }

                        style={{

                          padding:

                            "12px 14px",

                          textAlign:

                            "left",

                          fontSize:

                            "12px",

                          color:

                            "#475569",

                          letterSpacing:

                            "0.04em",

                          textTransform:

                            "uppercase",

                        }}

                      >

                        {heading}

                      </th>

                    ),

                  )}

                </tr>

              </thead>


              <tbody>

                {loadingSavedQuotations ? (

                  <tr>

                    <td

                      colSpan={

                        7

                      }

                      style={{

                        padding:

                          "34px",

                        textAlign:

                          "center",

                        color:

                          "#64748b",

                      }}

                    >

                      Loading saved quotations...

                    </td>

                  </tr>

                ) : filteredSavedQuotations

                    .length === 0 ? (

                  <tr>

                    <td

                      colSpan={

                        7

                      }

                      style={{

                        padding:

                          "34px",

                        textAlign:

                          "center",

                        color:

                          "#64748b",

                      }}

                    >

                      No saved quotations found.

                    </td>

                  </tr>

                ) : (

                  filteredSavedQuotations.map(

                    (

                      quotation,

                    ) => (

                      <tr

                        key={

                          quotation.id

                        }

                        style={{

                          borderBottom:

                            "1px solid #e2e8f0",

                        }}

                      >

                        <td

                          style={{

                            padding:

                              "14px",

                            fontWeight:

                              600,

                            color:

                              "#0f172a",

                          }}

                        >

                          {quotation

                            .quoteNumber ||

                            `Draft #${quotation.id}`}

                        </td>


                        <td

                          style={{

                            padding:

                              "14px",

                            color:

                              "#334155",

                          }}

                        >

                          {quotation

                            .projectName ||

                            "—"}

                        </td>


                        <td

                          style={{

                            padding:

                              "14px",

                            color:

                              "#334155",

                          }}

                        >

                          <div>

                            {quotation

                              .createdByName ||

                              quotation

                                .createdByEmail ||

                              "—"}

                          </div>


                          {quotation

                            .createdByName &&

                          quotation

                            .createdByEmail ? (

                            <div

                              style={{

                                marginTop:

                                  "3px",

                                color:

                                  "#64748b",

                                fontSize:

                                  "12px",

                              }}

                            >

                              {quotation

                                .createdByEmail}

                            </div>

                          ) : null}

                        </td>


                        <td

                          style={{

                            padding:

                              "14px",

                            color:

                              "#334155",

                          }}

                        >

                          {quotation

                            .quoteDate ||

                            "—"}

                        </td>


                        <td

                          style={{

                            padding:

                              "14px",

                          }}

                        >

                          <span

                            style={{

                              display:

                                "inline-block",

                              padding:

                                "5px 8px",

                              border:

                                quotation.status ===

                                "SAVED"

                                  ? "1px solid #86efac"

                                  : "1px solid #fde68a",

                              background:

                                quotation.status ===

                                "SAVED"

                                  ? "#f0fdf4"

                                  : "#fffbeb",

                              color:

                                quotation.status ===

                                "SAVED"

                                  ? "#166534"

                                  : "#92400e",

                              fontSize:

                                "11px",

                              fontWeight:

                                700,

                            }}

                          >

                            {quotation.status}

                          </span>

                        </td>


                        <td

                          style={{

                            padding:

                              "14px",

                            color:

                              "#64748b",

                            fontSize:

                              "13px",

                          }}

                        >

                          {formatServerDateTime(

                            quotation.updatedAt,

                          )}

                        </td>


                        <td

                          style={{

                            padding:

                              "14px",

                          }}

                        >

                          <div

                            style={{

                              display:

                                "flex",

                              gap:

                                "7px",

                              flexWrap:

                                "wrap",

                            }}

                          >

                            <button

                              type="button"

                              className="secondary-button"

                              onClick={() =>

                                void loadSavedQuotationIntoEditor(

                                  quotation.id,

                                  false,

                                )

                              }

                            >

                              Edit

                            </button>


                            <button

                              type="button"

                              className="secondary-button"

                              onClick={() =>

                                void loadSavedQuotationIntoEditor(

                                  quotation.id,

                                  true,

                                )

                              }

                            >

                              Preview

                            </button>


                            <button

                              type="button"

                              className="secondary-button"

                              disabled={

                                downloading

                              }

                              onClick={() =>

                                void handleDownloadSavedQuotation(

                                  quotation.id,

                                )

                              }

                            >

                              PDF

                            </button>


                            <button

                              type="button"

                              className="secondary-button"

                              onClick={() =>

                                void handleDeleteSavedQuotation(

                                  quotation.id,

                                )

                              }

                              style={{

                                color:

                                  "#b91c1c",

                                borderColor:

                                  "#fecaca",

                              }}

                            >

                              Delete

                            </button>

                          </div>

                        </td>

                      </tr>

                    ),

                  )

                )}

              </tbody>

            </table>

          </div>

        </main>

      </>

    );

  }





  if (showPreview) {

    return (

      <>

        <header className="topbar builder-topbar">

          <div className="brand-lockup">

            <div className="brand-mark">

              Q

            </div>



            <div>

              <strong className="brand-name">

                Alphanumeric QuoteDesk
</strong>



              <span className="brand-subtitle">

                Document

                Preview

              </span>

            </div>

          </div>



          <div className="builder-actions">

            <button

              type="button"

              className="secondary-button"

              onClick={() =>

                setShowPreview(

                  false,

                )

              }

            >

              Back to Editor

            </button>



            <button

              type="button"

              className="primary-button"

              disabled={

                downloading

              }

              onClick={

                handleDownload

              }

            >

              {downloading

                ? "Generating..."

                : "Download PDF"}

            </button>

          </div>

        </header>



        {error ? (

          <div className="global-error">

            {error}

          </div>

        ) : null}



        <main className="preview-only-stage">

          <PdfQuotationPreview

            data={

              pdfData

            }

          />

        </main>



        <FullQuotationImportModal

          open={

            showFullPdfImport

          }

          onClose={() =>

            setShowFullPdfImport(

              false,

            )

          }

          onImport={

            handleFullQuotationImport

          }

        />



        <PdfImportModal

          open={

            showPdfImport

          }

  columns={
    currentData.columns
  }

          onClose={() => {

            setShowPdfImport(

              false,

            );



            setPdfImportPartId(

              null,

            );

          }}

          onImport={

            handlePdfProductsImport

          }

        />

      </>

    );

  }





  /* =======================================================

     EDITOR

  ======================================================= */



  return (

    <>

      <header className="topbar builder-topbar">

        <div className="brand-lockup">

          <div className="brand-mark">

            Q

          </div>



          <div>

            <strong className="brand-name">

              Alphanumeric QuoteDesk
</strong>



            <span className="brand-subtitle">

              Create quotation

            </span>

          </div>

        </div>



        <div className="builder-actions">
          
          <button
            type="button"
            className="secondary-button"
            disabled={savingStatus !== null}
            onClick={() => {
              if (!window.confirm(
                "Start a new quotation? Save your current changes first."
              )) {
                return;
              }

              handleClearAll();
              setActiveEditorPage("first");
              setShowSavedQuotations(false);
              setShowPreview(false);
            }}
          >
            New Quotation
          </button>

<button

            type="button"

            className="secondary-button"

            onClick={

              handleClearAll

            }

          >

            Clear All

          </button>


          <button

            type="button"

            className="secondary-button"

            onClick={() =>

              setShowFullPdfImport(

                true,

              )

            }

          >

            Import Full Quotation PDF

          </button>



          <label className="template-switcher">

            <span>

              Template

            </span>



            <select

              value={

                currentData

                  .templateId

              }

              onChange={(

                event,

              ) =>

                handleTemplateChange(

                  event.target

                    .value as TemplateId,

                )

              }

            >

              <option value="classic">

                Classic

              </option>



              <option value="corporate">

                Corporate

              </option>



              <option value="modern">

                Modern

              </option>



              <option value="compact">

                Compact

              </option>

            </select>

          </label>



          {(isAdmin || !hideSavedQuotationsButton) && (
          <button

            type="button"

            className="secondary-button"

            onClick={() =>

              void handleOpenSavedQuotations()

            }

          >

            Saved Quotations

          </button>
          )}


          {savedQuotationStatus !==

          "SAVED" ? (

            <button

              type="button"

              className="secondary-button"

              disabled={

                savingStatus !==

                null

              }

              onClick={() =>

                void handleSaveQuotation(

                  "DRAFT",

                )

              }

            >

              {savingStatus ===

              "DRAFT"

                ? "Saving Draft..."

                : savedQuotationId !==

                    null &&

                  savedQuotationStatus ===

                    "DRAFT"

                  ? "Update Draft"

                  : "Save Draft"}

            </button>

          ) : null}


          <button

            type="button"

            className="secondary-button"

            disabled={

              savingStatus !==

              null

            }

            onClick={() =>

              void handleSaveQuotation(

                "SAVED",

              )

            }

          >

            {savingStatus ===

            "SAVED"

              ? "Saving..."

              : savedQuotationId !==

                  null

                ? "Update Quotation"

                : "Save Quotation"}

          </button>


          <button

            type="button"

            className="secondary-button"

            onClick={() => {

              setError(

                "",

              );



              setShowPreview(

                true,

              );

            }}

          >

            Preview

          </button>



          <button

            type="button"

            className="primary-button"

            disabled={

              downloading

            }

            onClick={

              handleDownload

            }

          >

            {downloading

              ? "Generating..."

              : "Download PDF"}

          </button>

        </div>

      </header>





      {error ? (

        <div className="global-error">

          {error}

        </div>

      ) : null}


      <div className={`qd-autosave qd-autosave--${autosaveState}`} role="status" aria-live="polite">
        <span className="qd-autosave__dot" aria-hidden="true" />
        {autosaveState === "saving" ? "Saving changes…" :
         autosaveState === "pending" ? "Unsaved changes · saving shortly" :
         autosaveState === "saved" ? `All changes saved${savedQuotationId !== null ? ` · #${savedQuotationId}` : ""}` :
         autosaveState === "error" ? "Autosave failed · retry or use Save Draft" :
         "Autosave is enabled"}
      </div>

      {saveMessage ? (

        <div

          role="status"

          style={{

            maxWidth:

              "1440px",

            margin:

              "12px auto 0",

            padding:

              "10px 14px",

            border:

              "1px solid #cbd5e1",

            background:

              "#f8fafc",

            color:

              "#0f172a",

            fontSize:

              "13px",

          }}

        >

          {saveMessage}


          {savedQuotationId !==

          null ? (

            <span

              style={{

                marginLeft:

                  "8px",

                color:

                  "#64748b",

              }}

            >

              Status:{" "}

              {savedQuotationStatus}

            </span>

          ) : null}

        </div>

      ) : null}





      <main

        className="builder-form-panel"

        style={{

          maxWidth:

            "1440px",



          margin:

            "0 auto",



          overflow:

            "visible",



          maxHeight:

            "none",

        }}

      >

        <div className="builder-intro">

          <p className="eyebrow">

            Quotation Builder

          </p>



          <h1>

            Create your quotation

          </h1>



          <p>

            Enter quotation

            information manually

            or import product

            details directly from

            an existing PDF.

          </p>

        </div>





        <div className="quotation-workspace-nav">
          <div className="quotation-workspace-nav__header">
            <div className="quotation-workspace-nav__title">
              <span className="quotation-workspace-nav__eyebrow">
                DOCUMENT EDITOR
              </span>

              <div className="quotation-workspace-nav__title-row">
                <h2>
                  Quotation Builder
                </h2>

                <span className="quotation-workspace-nav__page-count">
                  {activeEditorPage ===
                  "first"
                    ? "Page 01 of 03"
                    : activeEditorPage ===
                        "products"
                      ? "Page 02 of 03"
                      : "Page 03 of 03"}
                </span>
              </div>
            </div>

            <p className="quotation-workspace-nav__helper">
              Edit one quotation page at a time.
            </p>
          </div>

          <div
            className="quotation-workspace-tabs"
            role="tablist"
            aria-label="Quotation editor pages"
          >
            <button
              type="button"
              role="tab"
              aria-selected={
                activeEditorPage ===
                "first"
              }
              className={`quotation-workspace-tab ${
                activeEditorPage ===
                "first"
                  ? "is-active"
                  : ""
              }`}
              onClick={() =>
                setActiveEditorPage(
                  "first",
                )
              }
            >
              <span className="quotation-workspace-tab__index">
                01
              </span>

              <span className="quotation-workspace-tab__copy">
                <strong>
                  First Page
                </strong>

                <small>
                  Client, quotation, abstract
                </small>
              </span>
            </button>

            <div
              role="presentation"
              className={`quotation-workspace-tab quotation-workspace-tab--editable ${
                activeEditorPage === "products" ? "is-active" : ""
              }`}
            >
              <button
                type="button"
                role="tab"
                aria-selected={activeEditorPage === "products"}
                aria-label={`02 — ${currentData.boqHeading?.trim() || DEFAULT_BOQ_HEADING}`}
                className="quotation-workspace-tab__trigger"
                onClick={() => setActiveEditorPage("products")}
              />
              <span
                className="quotation-workspace-tab__index"
                aria-hidden="true"
              >
                02
              </span>

              <span className="quotation-workspace-tab__copy">
                <span className="quotation-workspace-tab__heading">
                  <strong>
                    {currentData.boqHeading?.trim() || DEFAULT_BOQ_HEADING}
                  </strong>
                  <button
                    type="button"
                    className="quotation-workspace-tab__edit"
                    aria-label="Edit BOQ heading"
                    title="Edit BOQ heading"
                    onClick={(event) => {
                      event.stopPropagation();
                      startEditingBoqHeading();
                    }}
                  >
                    <Pencil size={14} aria-hidden="true" />
                  </button>
                </span>

                <small>
                  Parts, import, products
                </small>
              </span>
            </div>

            <button
              type="button"
              role="tab"
              aria-selected={
                activeEditorPage ===
                "terms"
              }
              className={`quotation-workspace-tab ${
                activeEditorPage ===
                "terms"
                  ? "is-active"
                  : ""
              }`}
              onClick={() =>
                setActiveEditorPage(
                  "terms",
                )
              }
            >
              <span className="quotation-workspace-tab__index">
                03
              </span>

              <span className="quotation-workspace-tab__copy">
                <strong>
                  Terms & Conditions
                </strong>

                <small>
                  Terms, signature, bank
                </small>
              </span>
            </button>
          </div>
          {isEditingBoqHeading ? (
            <div className="boq-heading-editor">
              <Field label="BOQ Heading (Optional)">
                <input
                  type="text"
                  autoFocus
                  value={boqHeadingDraft}
                  onChange={(event) => setBoqHeadingDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      event.preventDefault();
                      saveBoqHeading();
                    }
                  }}
                />
              </Field>
              <button
                type="button"
                className="secondary-button"
                onClick={saveBoqHeading}
              >
                Save
              </button>
              <button
                type="button"
                className="secondary-button"
                onClick={restoreDefaultBoqHeading}
              >
                Restore Default
              </button>
            </div>
          ) : null}
        </div>


        {activeEditorPage ===
        "first" ? (
          <div
            className="quotation-editor-page-panel"
            role="tabpanel"
          >

        {/* ===============================================

            01 COMPANY

        =============================================== */}



        <Section
          title="01 — Company Branding"
          description="The company logo is fixed. The footer address is customizable for each quotation."
        >
          <div className="field-grid">
            <div className="field field--wide">
              <span>Company Logo</span>
              <img
                src={`${import.meta.env.BASE_URL}general-assets/company-logo.png`}
                alt="Alphanumeric Innovations logo"
                style={{
                  width: "220px",
                  maxWidth: "100%",
                  height: "85px",
                  objectFit: "contain",
                  objectPosition: "left center",
                }}
              />
            </div>
            <div className="field field--wide">
              <span>Company Footer Address (Optional)</span>
              <strong>{FIXED_COMPANY_NAME}</strong>
              <textarea
                rows={2}
                value={data.company.footerLine2?.trim()
                  ? data.company.footerLine2
                  : DEFAULT_COMPANY_FOOTER_ADDRESS}
                onChange={(event) =>
                  patchCompany({ footerLine2: event.target.value })
                }
              />
              <button
                type="button"
                className="secondary-button"
                onClick={() =>
                  patchCompany({
                    footerLine2: DEFAULT_COMPANY_FOOTER_ADDRESS,
                  })
                }
              >
                Restore Default
              </button>
            </div>
          </div>
        </Section>


        {/* ===============================================

            02 CLIENT

        =============================================== */}



        <Section

          title="02 — Client Information"

          description="Client details displayed on the first page."

        >

          <div className="field-grid">

            <Field label="Client Name">

              <input

                value={

                  currentData

                    .customer.name

                }

                onChange={(

                  event,

                ) =>

                  patchCustomer({

                    name:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="Company">

              <input

                value={

                  currentData

                    .customer

                    .company

                }

                onChange={(

                  event,

                ) =>

                  patchCustomer({

                    company:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="Client Number">

              <input

                value={

                  currentData

                    .customer.phone

                }

                onChange={(

                  event,

                ) =>

                  patchCustomer({

                    phone:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="Email">

              <input

                value={

                  currentData

                    .customer.email

                }

                onChange={(

                  event,

                ) =>

                  patchCustomer({

                    email:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field

              label="Client Address"

              wide

            >

              <textarea

                rows={3}

                value={

                  currentData

                    .customer

                    .address

                }

                onChange={(

                  event,

                ) =>

                  patchCustomer({

                    address:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="Client GST No.">

              <input

                value={

                  currentData

                    .customer.gstNo

                }

                onChange={(

                  event,

                ) =>

                  patchCustomer({

                    gstNo:

                      event.target

                        .value,

                  })

                }

              />

            </Field>

          </div>

        </Section>





        {/* ===============================================

            03 QUOTATION

        =============================================== */}



        <Section

          title="03 — Quotation Information"

          description="Quotation, project and MEP details."

        >

          <div className="field-grid">

            <Field label="Project Name">

              <input

                value={

                  currentData

                    .quote

                    .projectName

                }

                onChange={(

                  event,

                ) =>

                  patchQuote({

                    projectName:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="MEP Details">

              <input

                value={

                  currentData

                    .quote

                    .mepDetails

                }

                onChange={(

                  event,

                ) =>

                  patchQuote({

                    mepDetails:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="Site Location">

              <input

                value={

                  currentData

                    .quote

                    .siteLocation

                }

                onChange={(

                  event,

                ) =>

                  patchQuote({

                    siteLocation:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="Reference">

              <input

                value={

                  currentData

                    .quote

                    .reference

                }

                onChange={(

                  event,

                ) =>

                  patchQuote({

                    reference:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="Qt. No">

              <input

                value={

                  currentData

                    .quote

                    .quoteNumber

                }

                onChange={(

                  event,

                ) =>

                  patchQuote({

                    quoteNumber:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="Qt. Date">

              <input

                type="date"

                value={

                  currentData

                    .quote

                    .quoteDate

                }

                onChange={(

                  event,

                ) =>

                  patchQuote({

                    quoteDate:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field label="Valid Until">

              <input

                type="date"

                value={

                  currentData

                    .quote

                    .validUntil

                }

                onChange={(

                  event,

                ) =>

                  patchQuote({

                    validUntil:

                      event.target

                        .value,

                  })

                }

              />

            </Field>



            <Field

              label="Qt. Details"

              wide

            >

              <textarea

                rows={3}

                value={

                  currentData

                    .quote

                    .quoteDetails

                }

                onChange={(

                  event,

                ) =>

                  patchQuote({

                    quoteDetails:

                      event.target

                        .value,

                  })

                }

              />

            </Field>

          </div>

        </Section>





        {/* ===============================================

            04 ABSTRACT

        =============================================== */}



        <Section

          title="04 — Page 1 Abstract"

          description="Summary lines displayed on the quotation abstract page."

        >

          <div className="abstract-editor">

            <div className="abstract-column-controls">
              <strong>Abstract Table Columns</strong>
              <button
                type="button"
                className="secondary-button"
                onClick={() => setData(previous => ({
                  ...previous,
                  abstractColumns: [
                    ...normalizeQuotationForSave(previous).abstractColumns!,
                    { id: crypto.randomUUID(), label: "New Column", visible: true },
                  ],
                }))}
              >
                + Add Column
              </button>
            </div>
            <div className="abstract-visibility-controls" aria-label="Choose Abstract Table columns">
              {currentData.abstractColumns?.map(column => (
                <label key={column.id} className="abstract-visibility-option">
                  <input
                    type="checkbox"
                    checked={column.visible !== false}
                    onChange={event => setData(previous => {
                      const columns = normalizeQuotationForSave(previous).abstractColumns!;
                      if (!event.target.checked && columns.filter(existing => existing.visible !== false).length <= 1) {
                        return previous; // Keep one visible column so the table can render.
                      }
                      return {
                        ...previous,
                        abstractColumns: columns.map(existing => existing.id === column.id
                          ? { ...existing, visible: event.target.checked }
                          : existing),
                      };
                    })}
                  />
                  <span>{column.label || "Untitled Column"}</span>
                </label>
              ))}
            </div>
            <div className="abstract-table-scroll">
              {(() => {
                const visibleColumns = (currentData.abstractColumns ?? []).filter(column => column.visible !== false);
                const widthForColumn = (id: string) =>
                  id === "serial" ? "64px" : id === "parts" ? "88px"
                  : id === "description" ? "minmax(180px, 1fr)"
                  : "150px";
                const columnLayout = `${visibleColumns.map(column => widthForColumn(column.id)).join(" ")} 86px`;
                return <>
                  <div className="abstract-editor-header" style={{ "--abstract-columns": columnLayout } as CSSProperties}>
                    {visibleColumns.map(column => (
                      <div className="abstract-column-heading" key={column.id}>
                        <input
                          aria-label={`Rename ${column.label} column`}
                          value={column.label}
                          onChange={event => setData(previous => ({
                            ...previous,
                            abstractColumns: normalizeQuotationForSave(previous).abstractColumns!.map(existing => existing.id === column.id
                              ? { ...existing, label: event.target.value } : existing),
                          }))}
                        />
                        {!['serial', 'parts', 'description', 'price'].includes(column.id) && (
                          <button type="button" aria-label={`Remove ${column.label} column`}
                            onClick={() => setData(previous => ({
                              ...previous,
                              abstractColumns: previous.abstractColumns?.filter(existing => existing.id !== column.id),
                              abstractItems: previous.abstractItems.map(item => {
                                const customValues = { ...item.customValues };
                                delete customValues[column.id];
                                return { ...item, customValues };
                              }),
                            }))}>×</button>
                        )}
                      </div>
                    ))}
                    <span>Action</span>
                  </div>
                  {currentData.abstractItems.map((item, index) => (
                    <div className="abstract-editor-row" key={item.id}
                      style={{ "--abstract-columns": columnLayout } as CSSProperties}>
                      {visibleColumns.map(column => {
                        if (column.id === "serial") {
                          return <span key={column.id} className="abstract-serial">{index + 1}</span>;
                        }
                        if (column.id === "parts") {
                          return <span key={column.id} className="abstract-part-label">{getPartLetterLabel(index)}</span>;
                        }
                        if (column.id === "description") {
                          return <input key={column.id} value={item.description} placeholder="Description"
                            onChange={event => updateAbstractItem(item.id, { description: event.target.value })} />;
                        }
                        if (column.id === "price") {
                          return <div key={column.id} style={{ display: "flex", gap: 6 }}>
                            <input
                              type="number"
                              min="0"
                              step="0.01"
                              value={abstractItemAmount(item.id)}
                              readOnly={hasCalculatedCostColumns && !item.priceIsManual}
                              onChange={event => updateAbstractItem(item.id, {
                                price: Number(event.target.value),
                                priceIsManual: true,
                              })}
                            />
                            {hasManualAbstractPrice(item) ? (
                              <button
                                type="button"
                                className="text-button"
                                aria-label={`Use BOQ total for ${getPartLetterLabel(index)}`}
                                onClick={() => updateAbstractItem(item.id, {
                                  priceIsManual: false,
                                })}
                              >
                                Use BOQ Total
                              </button>
                            ) : null}
                          </div>;
                        }
                        return <input key={column.id} aria-label={`${column.label} for row ${index + 1}`}
                          value={item.customValues?.[column.id] ?? ''}
                          onChange={event => updateAbstractItem(item.id, {
                            customValues: { ...item.customValues, [column.id]: event.target.value },
                          })} />;
                      })}
                      <button type="button" className="text-button danger"
                        onClick={() => removeAbstractItem(item.id)}>Remove</button>
                    </div>
                  ))}
                </>;
              })()}
            </div>

            <div className="abstract-editor-footer">

              <button

                type="button"

                className="secondary-button"

                onClick={

                  addAbstractItem

                }

              >

                + Add Abstract Item

              </button>



              <div className="abstract-editor-total">

                <span>

                  Total

                </span>



                <strong>

                  ₹

                  {abstractTotal.toLocaleString(

                    "en-IN",

                    {

                      minimumFractionDigits:

                        2,



                      maximumFractionDigits:

                        2,

                    },

                  )}

                </strong>

              </div>

            </div>

          </div>

        </Section>











          </div>
        ) : null}


        {activeEditorPage ===
        "products" ? (
          <div
            className="quotation-editor-page-panel"
            role="tabpanel"
          >

        {/* ===============================================

            06 PRODUCTS BY ABSTRACT PART

        =============================================== */}



        <Section

          title="06 — Detailed Item Details"

          description={currentData.abstractColumns?.find(column => column.id === "parts")?.visible === false
            ? "Products are displayed in one table. Enable the Parts column in Abstract to restore separate Part tables."
            : "Each Abstract row becomes a Part. Upload a PDF or add/edit products manually inside the required Part."}

        >

          <label style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16, fontWeight: 600 }}>
            <input
              type="checkbox"
              checked={currentData.gstEnabled ?? false}
              onChange={(event) =>
                setData((previous) => ({
                  ...previous,
                  gstEnabled: event.target.checked,
                  products: previous.products.map((product) => ({
                    ...product,
                    gstRate: event.target.checked ? 18 : 0,
                  })),
                }))
              }
            />
            Enable GST (18%) for this quotation
          </label>
          <div className="parts-editor">
            {/* Parts visibility controls presentation only; stored associations are preserved. */}
            {currentData.abstractColumns?.find(column => column.id === "parts")?.visible === false ? (
              <div className="part-product-card">
                <div className="part-product-card__header">
                  <div>
                    <h3>Products BOQ</h3>
                    <p>All products in one table. Enable Parts in the Abstract Table to restore groups.</p>
                  </div>
                  <button type="button" className="secondary-button" onClick={() => {
                    setPdfImportPartId(currentData.abstractItems[0]?.id ?? null);
                    setShowPdfImport(true);
                  }}>Upload Product PDF</button>
                </div>
                <ProductEditor
                  gstEnabled={currentData.gstEnabled ?? false}
                  allowLegacyCostSuggestions
                  autoMigrateLegacyCostColumns={savedQuotationStatus !== "SAVED"}
                  includeRateInAmount={currentData.includeRateInAmount ?? true}
                  onIncludeRateInAmountChange={include =>
                    setData(previous => ({ ...previous, includeRateInAmount: include }))}
                  products={currentData.products}
                  columns={currentData.columns}
                  onChange={products => setData(previous => {
                    const knownPartIds = new Map(previous.products.map(product => [product.id, product.abstractItemId]));
                    const defaultPartId = previous.abstractItems[0]?.id ?? "";
                    return {
                      ...previous,
                      products: products.map(product => ({
                        ...product,
                        abstractItemId: knownPartIds.get(product.id) ?? defaultPartId,
                      })),
                    };
                  })}
                  onColumnsChange={columns => setData(previous => ({ ...previous, columns }))}
                />
              </div>
            ) : currentData.abstractItems.map(

              (

                abstractItem,

                partIndex,

              ) => {

                const partProducts =

                  currentData.products.filter(

                    (product) =>

                      resolveProductPartId(

                        product,

                        currentData.abstractItems,

                      ) ===

                      abstractItem.id,

                  );



                return (

                  <div

                    className="part-product-card"

                    key={

                      abstractItem.id

                    }

                  >

                    <div className="part-product-card__header">

                      <div>

                        <div className="part-product-card__number">

                          {getPartLetterLabel(
                            partIndex,
                          )}

                        </div>



                        <h3>

                          {abstractItem.description

                            .trim() ||

                            `Abstract Row ${partIndex + 1}`}

                        </h3>

                      </div>



                      <button

                        type="button"

                        className="secondary-button"

                        onClick={() => {

                          setPdfImportPartId(

                            abstractItem.id,

                          );



                          setShowPdfImport(

                            true,

                          );

                        }}

                      >

                        Upload PDF for {getPartLetterLabel(
                          partIndex,
                        )}

                      </button>

                    </div>



                    <ProductEditor
                      gstEnabled={currentData.gstEnabled ?? false}
                      allowLegacyCostSuggestions
                      autoMigrateLegacyCostColumns={savedQuotationStatus !== "SAVED"}
                      includeRateInAmount={
                        currentData.partIncludeRateInAmount?.[abstractItem.id] ??
                        currentData.includeRateInAmount ??
                        true
                      }
                      onIncludeRateInAmountChange={include =>
                        setData(previous => ({
                          ...previous,
                          partIncludeRateInAmount: {
                            ...previous.partIncludeRateInAmount,
                            [abstractItem.id]: include,
                          },
                        }))}

                      products={

                        partProducts

                      }

                      columns={

                        currentData.partColumns?.[abstractItem.id] ??
                        currentData.columns

                      }

                      onChange={(

                        products,

                      ) =>

                        setData(

                          (

                            previous,

                          ) => {

                            const otherProducts =

                              previous.products.filter(

                                (product) =>

                                  resolveProductPartId(

                                    product,

                                    previous.abstractItems,

                                  ) !==

                                  abstractItem.id,

                              );



                            const nextPartProducts =

                              products.map(

                                (product) => ({

                                  ...product,



                                  abstractItemId:

                                    abstractItem.id,

                                }),

                              );



                            return {

                              ...previous,



                              products: [

                                ...otherProducts,

                                ...nextPartProducts,

                              ],

                            };

                          },

                        )

                      }

                      onColumnsChange={(columns) =>
                        setData(
                          previous => ({
                            ...previous,
                            partColumns: {
                              ...previous.partColumns,
                              [abstractItem.id]: columns,
                            },
                          }),
                        )
                      }

                    />

                  </div>

                );

              },

            )}

          </div>

        </Section>





        {/* ===============================================

            07 NOTES

        =============================================== */}



        <Section

          title="07 — Notes"

          description="Optional notes displayed in the quotation."

        >

          <div className="field-grid">

            <Field

              label="Notes"

              wide

            >

              <textarea

                rows={4}

                value={

                  currentData.notes

                }

                onChange={(

                  event,

                ) =>

                  setData(

                    (

                      previous,

                    ) => ({

                      ...previous,



                      notes:

                        event

                          .target

                          .value,

                    }),

                  )

                }

              />

            </Field>

          </div>

        </Section>





          </div>
        ) : null}


        {activeEditorPage ===
        "terms" ? (
          <div
            className="quotation-editor-page-panel"
            role="tabpanel"
          >

        {/* ===============================================
            08 TERMS
        =============================================== */}

        <TermsEditor
          terms={
            currentData.terms
          }
          onChange={
            handleTermsChange
          }
        />





        {/* ===============================================
            09 SIGNATURE & BANK DETAILS
        =============================================== */}

        <Section
          title="09 — Digital Signature & Bank Details"
          description="A default signature is applied automatically. Upload a different signature for this quotation when needed; bank details remain fixed."
        >
          <div className="signature-bank-editor">
            <div className="signature-bank-editor__group">
              <h3>
                Digital Signature
              </h3>

              <div className="signature-upload-area">
                <Field label="Upload Different Signature (Optional)" wide>
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={handleSignatureUpload}
                  />
                </Field>

                <div className="signature-image-review">
                  <img
                    src={
                      currentData.company.signatureImageDataUrl ||
                      `${import.meta.env.BASE_URL}general-assets/default-signature.png`
                    }
                    alt={
                      currentData.company.signatureImageDataUrl
                        ? "Custom signature for this quotation"
                        : "Default authorized signature"
                    }
                  />
                  <p>
                    {currentData.company.signatureImageDataUrl
                      ? "Custom signature selected for this quotation."
                      : "Default signature selected automatically."}
                  </p>
                  {currentData.company.signatureImageDataUrl ? (
                    <button
                      type="button"
                      className="secondary-button"
                      onClick={() =>
                        patchCompany({ signatureImageDataUrl: "" })
                      }
                    >
                      Restore Default Signature
                    </button>
                  ) : null}
                </div>
              </div>
            </div>

            <div className="signature-bank-editor__group">
              <div className="fixed-bank-heading-row">
                <h3>
                  Bank Details
                </h3>

                <span className="fixed-bank-badge">
                  FIXED
                </span>
              </div>

              <div className="fixed-bank-details">
                <div className="fixed-bank-details__row">
                  <span>Account Name</span>
                  <strong>ALPHANUMERIC INNOVATIONS PVT LTD</strong>
                </div>

                <div className="fixed-bank-details__row">
                  <span>Account Number</span>
                  <strong>50200123600412</strong>
                </div>

                <div className="fixed-bank-details__row">
                  <span>IFSC Code</span>
                  <strong>HDFC0009607</strong>
                </div>

                <div className="fixed-bank-details__row">
                  <span>Branch Name</span>
                  <strong>Hitech City-3</strong>
                </div>
              </div>

              <p className="fixed-bank-note">
                These bank details are locked and used automatically in Preview and Download PDF.
              </p>
            </div>
          </div>
        </Section>


          </div>
        ) : null}





        {/* ===============================================

            BOTTOM ACTIONS

        =============================================== */}



        <div className="builder-bottom-actions">
          <button

            type="button"

            className="secondary-button"

            onClick={() => {

              setError(

                "",

              );



              setShowPreview(

                true,

              );

            }}

          >

            Preview

          </button>



          <button

            type="button"

            className="primary-button"

            disabled={

              downloading

            }

            onClick={

              handleDownload

            }

          >

            {downloading

              ? "Generating..."

              : "Download PDF"}

          </button>

        </div>

      </main>





      {/* ===============================================

          FULL QUOTATION PDF IMPORT MODAL

          Separate from the existing part-wise product importer.

      =============================================== */}


      <FullQuotationImportModal

        open={

          showFullPdfImport

        }

        onClose={() =>

          setShowFullPdfImport(

            false,

          )

        }

        onImport={

          handleFullQuotationImport

        }

      />



      {/* ===============================================

          PDF IMPORT MODAL

      =============================================== */}



      <PdfImportModal

        open={

          showPdfImport

        }

  columns={
    currentData.columns
  }

        onClose={() => {

          setShowPdfImport(

            false,

          );



          setPdfImportPartId(

            null,

          );

        }}

        onImport={

          handlePdfProductsImport

        }

      />

    </>

  );

}