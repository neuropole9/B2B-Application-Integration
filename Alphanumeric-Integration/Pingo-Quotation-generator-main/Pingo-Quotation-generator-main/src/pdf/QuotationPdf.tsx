import { Document, Image, Page, StyleSheet, Text, View } from "@react-pdf/renderer";
import type { CompanySettings, Customer, EditableSection, Quotation } from "../domain/types";
import { calculateTotals, currencyFormatter, rowAmount } from "../domain/calculations";

const alphaLogoUrl = new URL("../assets/alpha-logo-header.png", import.meta.url).toString();

interface Props {
  quotation: Quotation;
  company: CompanySettings;
  customer?: Customer;
  hiddenPanels?: string[];
  signatureImageDataUrl?: string;
}

const styles = StyleSheet.create({
  page: { padding: 34, paddingTop: 76, paddingBottom: 58, fontSize: 9, fontFamily: "Helvetica", color: "#1d1d1f" },
  brand: { position: "absolute", top: 18, left: 34, right: 34, flexDirection: "row", justifyContent: "flex-end", alignItems: "flex-start" },
  logo: { width: 165, height: 50, objectFit: "contain" },
  section: { marginTop: 10 },
  heading: { fontSize: 12, fontFamily: "Helvetica-Bold", marginBottom: 6, color: "#2a2f36" },
  row: { flexDirection: "row" },
  box: { border: "1 solid #2d2d2d" },
  cell: { borderRight: "1 solid #2d2d2d", borderBottom: "1 solid #2d2d2d", padding: 4 },
  label: { fontFamily: "Helvetica-Bold", color: "#3f4650" },
  tableHeader: { backgroundColor: "#eef1f4", fontFamily: "Helvetica-Bold" },
  specGroupLabel: { backgroundColor: "#f2f5f8", color: "#243746", fontSize: 8.6 },
  specLabel: { backgroundColor: "#fafbfc", fontFamily: "Helvetica-Bold", fontSize: 8.1 },
  groupCell: {
    borderRight: "1 solid #2d2d2d",
    padding: 4,
    justifyContent: "center",
    alignItems: "center"
  },
  right: { textAlign: "right" },
  center: { textAlign: "center" },
  footer: {
    position: "absolute",
    left: 34,
    right: 34,
    bottom: 16,
    alignItems: "center",
    color: "#333"
  },
  footerName: { fontFamily: "Helvetica-Bold", fontSize: 10, marginBottom: 3, textAlign: "center" },
  footerLine: { fontSize: 8, textAlign: "center", marginBottom: 2 },
  footerContact: { flexDirection: "row", justifyContent: "center", gap: 8, fontSize: 8 },
  fine: { fontSize: 8, color: "#4d5560" },
  paragraph: { marginBottom: 6, lineHeight: 1.35 },
  image: { width: "100%", height: 145, objectFit: "contain", border: "1 solid #d1d5db", marginTop: 4 },
  productImageRow: { flexDirection: "row", justifyContent: "space-between", marginBottom: 8 },
  productImageCard: { width: "49%" },
  signature: { marginTop: 18 },
  signatureSpace: { height: 52, justifyContent: "center" },
  signatureImage: { width: 110, height: 45, objectFit: "contain" }
});

const Field = ({ label, value }: { label: string; value?: string }) => (
  <View style={[styles.row, { minHeight: 20 }]}>
    <Text style={[styles.cell, styles.label, { width: "28%" }]}>{label}</Text>
    <Text style={[styles.cell, { width: "72%", borderRight: 0 }]}>{value || "-"}</Text>
  </View>
);

function Header({ company }: { company: CompanySettings }) {
  return (
    <View style={styles.brand} fixed>
      <Image src={company.logoDataUrl || alphaLogoUrl} style={styles.logo} />
    </View>
  );
}

function Footer({ company }: { company: CompanySettings }) {
  return (
    <View style={styles.footer} fixed>
      <Text style={styles.footerName}>{company.legalName}</Text>
      <Text style={styles.footerLine}>{company.address}</Text>
      <View style={styles.footerContact}>
        {company.website ? <Text>{company.website}</Text> : null}
        {company.website && company.email ? <Text>|</Text> : null}
        {company.email ? <Text>{company.email}</Text> : null}
      </View>
    </View>
  );
}

function AbstractTable({ quotation }: { quotation: Quotation }) {
  const formatter = currencyFormatter(quotation.currency);
  const formatAmount = (amount: number) => formatter.format(amount).replace(/₹/g, "Rs ");
  const totals = calculateTotals(quotation);
  return (
    <View style={[styles.section, styles.box]}>
      <View style={[styles.row, styles.tableHeader]}>
        {quotation.columns.map((column) => (
          <Text key={column.id} style={[styles.cell, { width: `${column.width}%` }, column.role !== "description" ? styles.center : undefined]}>
            {column.header}
          </Text>
        ))}
      </View>
      {quotation.rows.map((row, rowIndex) => (
        <View key={row.id} style={styles.row} wrap={false}>
          {quotation.columns.map((column) => {
            const amount = column.role === "amount" ? rowAmount(row, quotation) : null;
            const value =
              column.role === "serial"
                ? String(rowIndex + 1)
                : column.role === "amount"
                  ? amount
                    ? formatAmount(Number(amount.toFixed(2)))
                    : ""
                  : row.cells[column.id]?.value ?? "";
            return (
              <Text
                key={column.id}
                style={[styles.cell, { width: `${column.width}%` }, ["quantity", "rate", "amount"].includes(column.role) ? styles.right : undefined]}
              >
                {value}
              </Text>
            );
          })}
        </View>
      ))}
      <View style={styles.row} wrap={false}>
        <Text style={[styles.cell, styles.right, styles.label, { width: "85%" }]}>Subtotal</Text>
        <Text style={[styles.cell, styles.right, { width: "15%", borderRight: 0 }]}>{formatAmount(Number(totals.subtotal))}</Text>
      </View>
      {Number(totals.discount) > 0 ? (
        <View style={styles.row} wrap={false}>
          <Text style={[styles.cell, styles.right, styles.label, { width: "85%" }]}>{quotation.financialConfig.discountLabel}</Text>
          <Text style={[styles.cell, styles.right, { width: "15%", borderRight: 0 }]}>{formatAmount(Number(totals.discount))}</Text>
        </View>
      ) : null}
      {totals.taxes.map((tax) => (
        <View key={tax.label} style={styles.row} wrap={false}>
          <Text style={[styles.cell, styles.right, styles.label, { width: "85%" }]}>{tax.label}</Text>
          <Text style={[styles.cell, styles.right, { width: "15%", borderRight: 0 }]}>{formatAmount(Number(tax.amount))}</Text>
        </View>
      ))}
      <View style={styles.row} wrap={false}>
        <Text style={[styles.cell, styles.right, styles.label, { width: "85%", borderBottom: 0 }]}>Grand Total</Text>
        <Text style={[styles.cell, styles.right, styles.label, { width: "15%", borderRight: 0, borderBottom: 0 }]}>
          {formatAmount(Number(totals.grandTotal))}
        </Text>
      </View>
    </View>
  );
}

/** Helvetica is the embedded PDF font; use its safely supported ASCII equivalents for
 * technical mathematical glyphs (the editable source data retains Unicode symbols). */
function technicalText(value: string): string {
  return value.replaceAll("≥", ">=").replaceAll("≤", "<=").replaceAll("×", "x")
    .replaceAll("²", "2").replaceAll("±", "+/-").replaceAll("°", " deg")
    .replaceAll("–", "-").replaceAll("—", "-");
}

function SectionBlock({ section, quotation }: { section: EditableSection; quotation: Quotation }) {
  const isTerms = section.id === "terms";
  const kind = section.kind ?? (section.tableGroups?.length ? "grouped" : "text");
  const productImageRows = Array.from({ length: Math.ceil(quotation.productImages.length / 2) }, (_, index) =>
    quotation.productImages.slice(index * 2, index * 2 + 2)
  );
  return (
    <View style={styles.section}>
      <Text style={styles.heading}>{section.title}</Text>
      {section.body ? <Text style={styles.paragraph}>{section.body}</Text> : null}
      {kind === "product-description" ? (
        quotation.productDescription.filter(Boolean).map((entry, index) => (
          <Text key={`${section.id}-${index}`} style={{ marginBottom: 4 }}>{String.fromCharCode(97 + index)}. {entry}</Text>
        ))
      ) : null}
      {kind === "product-images" && productImageRows.length ? (
        productImageRows.map((images, rowIndex) => (
          <View key={`product-image-row-${rowIndex}`} style={styles.productImageRow} wrap={false}>
            {images.map((image) => (
              <View key={image.id} style={styles.productImageCard}>
                <Text>{image.caption}</Text>
                <Image src={image.dataUrl} style={styles.image} />
              </View>
            ))}
          </View>
        ))
      ) : null}
      {kind === "specifications" && section.specGroups?.length ? (
        <View style={[styles.box, { marginTop: 4 }]}>
          {section.specGroups.flatMap((group) => group.rows.filter((row) => row.pairs.length).flatMap((row, rowIndex) => (
            // More than two pairs are wrapped to a continuation line, so the PDF
            // stays readable instead of compressing 6+ cells into tiny columns.
            Array.from({ length: Math.ceil(row.pairs.length / 2) }, (_, lineIndex) => {
              const linePairs = row.pairs.slice(lineIndex * 2, lineIndex * 2 + 2);
              return (
                <View key={`${group.id}-${row.id}-${lineIndex}`} style={styles.row} wrap={false}>
                  <Text style={[styles.cell, styles.label, styles.specGroupLabel, { width: "18%" }]}>{rowIndex === 0 && lineIndex === 0 ? group.title : ""}</Text>
                  <View style={{ width: "82%", flexDirection: "row", alignItems: "stretch" }}>
                    {linePairs.map((pair, pairIndex) => (
                      <View key={pair.id} style={{ width: `${100 / linePairs.length}%`, flexDirection: "row" }}>
                        <Text style={[styles.cell, styles.specLabel, { width: "46%" }]}>{technicalText(pair.label)}</Text>
                        <Text style={[styles.cell, { width: "54%", borderRight: pairIndex === linePairs.length - 1 ? 0 : "1 solid #2d2d2d" }]}>{technicalText(pair.value)}</Text>
                      </View>
                    ))}
                  </View>
                </View>
              );
            })
          )))}
        </View>
      ) : null}
      {kind === "grouped" && section.tableGroups?.length ? (
        <View style={[styles.box, { marginTop: 4 }]}>
          <View style={[styles.row, styles.tableHeader]}>
            <Text style={[styles.cell, { width: "24%" }]}>Project</Text>
            <Text style={[styles.cell, { width: "24%" }]}>Requirement</Text>
            <Text style={[styles.cell, { width: "52%", borderRight: 0 }]}>Description</Text>
          </View>
          {section.tableGroups.flatMap((group) => group.rows.map((row) => (
            <View key={`${group.id}-${row.id}`} style={styles.row} wrap={false}>
              <Text style={[styles.cell, styles.label, { width: "24%" }]}>{group.title}</Text>
              <Text style={[styles.cell, styles.label, { width: "24%" }]}>{row.label}</Text>
              <Text style={[styles.cell, { width: "52%", borderRight: 0 }]}>{row.description}</Text>
            </View>
          )))}
        </View>
      ) : null}
      {kind === "text" && isTerms && section.entries.some(Boolean) ? (
        <View style={[styles.box, { marginTop: 4 }]}>
          {section.entries.filter(Boolean).map((entry, index) => (
            <View key={`${section.id}-${index}`} style={styles.row} wrap={false}>
              <Text style={[styles.cell, styles.label, styles.center, { width: "10%" }]}>{index + 1}.</Text>
              <Text style={[styles.cell, { width: "90%", borderRight: 0 }]}>{entry}</Text>
            </View>
          ))}
        </View>
      ) : kind === "text" ? section.entries.filter(Boolean).map((entry, index) => (
        <Text key={`${section.id}-${index}`} style={{ marginBottom: 4 }}>
          {index + 1}. {entry}
        </Text>
      )) : null}
    </View>
  );
}

export function QuotationPdf({ quotation, company, customer, hiddenPanels = [], signatureImageDataUrl }: Props) {
  const selectedCustomer = quotation.customerSnapshot ?? customer;
  const orderedSections = quotation.sections.filter((section) => (
    section.enabled
    && (section.kind !== "product-images" || quotation.productImages.length > 0)
    && (section.kind !== "specifications" || (section.specGroups ?? []).some((group) => group.rows.some((row) => row.pairs.length)))
  )).sort((a, b) => a.order - b.order);
  const isHidden = (panelId: string) => hiddenPanels.includes(panelId);

  return (
    <Document title={`${quotation.quoteNumber} quotation`}>
      <Page size="A4" style={styles.page} wrap>
        <Text fixed style={{ position: "absolute", top: 24, left: 34, fontSize: 8, color: "#6b7280" }} render={({ pageNumber, totalPages }) => `${pageNumber} / ${totalPages}`} />
        <Header company={company} />
        {!isHidden("customers") ? (
          <View style={[styles.box, styles.section]}>
            <Field label="Client Details" value={selectedCustomer?.companyName} />
            <Field label="Contact" value={selectedCustomer?.contactPerson} />
            <Field label="Address" value={selectedCustomer?.address} />
          </View>
        ) : null}
        {!isHidden("metadata") ? (
          <View style={[styles.box, styles.section]}>
            <Field label="Quote No" value={quotation.quoteNumber} />
            <Field label="Date" value={quotation.date} />
            <Field label="Panel" value={quotation.panel} />
            <Field label="Project Type" value={quotation.projectType} />
            <Field label="Site Location" value={quotation.siteLocation} />
            <Field label="Subject" value={quotation.subject} />
          </View>
        ) : null}
        {!isHidden("equipment") ? (
          <View style={[styles.section, styles.box]}>
            <View style={[styles.row, styles.tableHeader]}>
              <Text style={[styles.cell, { width: "28%" }]}>Cabinet Information</Text>
              <Text style={[styles.cell, { width: "28%" }]}>Module Information</Text>
              <Text style={[styles.cell, { width: "22%" }]}>Screen Size MM</Text>
              <Text style={[styles.cell, { width: "22%", borderRight: 0 }]}>Feet</Text>
            </View>
            <View style={styles.row}>
              <Text style={[styles.cell, { width: "28%" }]}>Size: {quotation.equipment.cabinetSize}{"\n"}Qty: {quotation.equipment.cabinetQuantity}</Text>
              <Text style={[styles.cell, { width: "28%" }]}>Module: {quotation.equipment.moduleSize}{"\n"}Dot: {quotation.equipment.moduleDot}</Text>
              <Text style={[styles.cell, { width: "22%" }]}>H: {quotation.equipment.screenHeightMm}{"\n"}W: {quotation.equipment.screenWidthMm}</Text>
              <Text style={[styles.cell, { width: "22%", borderRight: 0 }]}>H: {quotation.equipment.screenHeightFt}{"\n"}W: {quotation.equipment.screenWidthFt}</Text>
            </View>
          </View>
        ) : null}
        {!isHidden("abstract") ? <AbstractTable quotation={quotation} /> : null}
        <Footer company={company} />
        {!isHidden("sections") ? (
          <>
            {orderedSections.map((section) => <SectionBlock key={section.id} section={section} quotation={quotation} />)}
          </>
        ) : (
          <View style={styles.section}>
            <Text style={styles.fine}>Additional sections are hidden for this quotation layout.</Text>
          </View>
        )}
      {!isHidden("sections") ? <View>
        <View style={styles.signature} wrap={false}>
          <Text>{quotation.closingStatement}</Text>
          <Text style={{ marginTop: 14 }}>Yours faithfully,</Text>
          <Text style={[styles.label, { marginTop: 14 }]}>{company.legalName}</Text>
          <View style={styles.signatureSpace}>
            {signatureImageDataUrl ? <Image src={signatureImageDataUrl} style={styles.signatureImage} /> : null}
          </View>
          <Text>{company.signatoryName || "Authorized Signatory"}</Text>
          {company.signatoryDesignation ? <Text style={styles.fine}>{company.signatoryDesignation}</Text> : null}
        </View>
      </View> : null}
      </Page>
    </Document>
  );
}
