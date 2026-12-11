import { pdf } from "@react-pdf/renderer";
import { writeFile, mkdir } from "node:fs/promises";
import { join } from "node:path";
import React from "react";
import { defaultColumns, initialState, makeQuotation, makeRow } from "../src/domain/defaults";
import { QuotationPdf } from "../src/pdf/QuotationPdf";

const outputDir = join(process.cwd(), "outputs", "demo-pdfs");
await mkdir(outputDir, { recursive: true });

const state = initialState();
const customer = state.customers[0];
const columns = defaultColumns();

const cases = [
  {
    name: "two-short-rows",
    quote: (() => {
      const quote = makeQuotation(customer.id, "ANI/QTN/2026-DEMO-2");
      quote.rows = quote.rows.slice(0, 2);
      return quote;
    })()
  },
  {
    name: "ten-short-rows",
    quote: (() => {
      const quote = makeQuotation(customer.id, "ANI/QTN/2026-DEMO-10");
      quote.rows = Array.from({ length: 10 }, (_, index) =>
        makeRow(columns, { description: `LED display commercial item ${index + 1}`, unit: "Set", quantity: "1", rate: String(10000 + index) })
      );
      return quote;
    })()
  },
  {
    name: "long-content",
    quote: (() => {
      const quote = makeQuotation(customer.id, "ANI/QTN/2026-DEMO-LONG");
      quote.rows = Array.from({ length: 10 }, (_, index) =>
        makeRow(columns, {
          description: `Long description item ${index + 1}: supply, installation, testing and commissioning with extended cable routing, mounting coordination and site-readiness assumptions.`,
          unit: "Set",
          quantity: "1.25",
          rate: "12345.67"
        })
      );
      quote.sections = quote.sections.map((section) =>
        section.id === "terms"
          ? {
              ...section,
              entries: [
                ...section.entries,
                "Long terms continue across pages without clipping, hidden overflow or forced one-page shrinking.",
                "Final commercial terms must be confirmed by authorized staff before customer issue."
              ]
            }
          : section
      );
      return quote;
    })()
  }
];

for (const item of cases) {
  const blob = await pdf(React.createElement(QuotationPdf, { quotation: item.quote, company: state.company, customer }) as never).toBlob();
  const buffer = Buffer.from(await blob.arrayBuffer());
  await writeFile(join(outputDir, `${item.name}.pdf`), buffer);
  console.log(`${item.name}.pdf ${buffer.length} bytes`);
}
