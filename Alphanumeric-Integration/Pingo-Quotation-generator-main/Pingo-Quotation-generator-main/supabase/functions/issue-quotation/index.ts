import { createClient } from "https://esm.sh/@supabase/supabase-js@2.57.4";

type Totals = { subtotal: string; discount: string; taxable: string; taxes: Array<{ label: string; amount: string }>; grandTotal: string };

function bad(message: string, status = 400) {
  return new Response(JSON.stringify({ error: message }), { status, headers: { "content-type": "application/json" } });
}

Deno.serve(async (request) => {
  const authHeader = request.headers.get("authorization");
  if (!authHeader) return bad("Missing authorization.", 401);

  const { quotationId, pdfBase64, totals } = (await request.json()) as {
    quotationId: string;
    pdfBase64: string;
    totals: Totals;
  };
  if (!quotationId || !pdfBase64 || !totals) return bad("Missing quotation issue payload.");

  const supabase = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, {
    global: { headers: { Authorization: authHeader } }
  });

  const { data: userData, error: userError } = await supabase.auth.getUser();
  if (userError || !userData.user) return bad("Unauthenticated.", 401);

  const { data: quotation, error: quoteError } = await supabase.from("quotations").select("*").eq("id", quotationId).single();
  if (quoteError || !quotation) return bad("Quotation not found.", 404);
  if (quotation.status === "issued") return bad("Quotation is already issued.", 409);
  if ((quotation.rows ?? []).length > 10) return bad("Quotation Abstract cannot exceed 10 rows.");
  if ((quotation.columns ?? []).length > 8) return bad("Quotation Abstract cannot exceed 8 columns.");

  const storagePath = `${quotation.organization_id}/${quotation.id}/revision-${quotation.revision}.pdf`;
  const bytes = Uint8Array.from(atob(pdfBase64), (char) => char.charCodeAt(0));
  const upload = await supabase.storage.from("issued-pdfs").upload(storagePath, bytes, {
    contentType: "application/pdf",
    upsert: false
  });
  if (upload.error) return bad(`Could not store issued PDF: ${upload.error.message}`, 500);

  const update = await supabase
    .from("quotations")
    .update({
      status: "issued",
      issued_at: new Date().toISOString(),
      issued_totals: totals,
      customer_snapshot: quotation.customer_snapshot,
      company_snapshot: quotation.company_snapshot
    })
    .eq("id", quotation.id)
    .eq("version", quotation.version);
  if (update.error) return bad(`Could not issue quotation: ${update.error.message}`, 409);

  await supabase.from("issued_documents").insert({
    quotation_id: quotation.id,
    organization_id: quotation.organization_id,
    storage_path: storagePath
  });
  await supabase.from("audit_events").insert({
    organization_id: quotation.organization_id,
    actor_id: userData.user.id,
    event_type: "quotation.issued",
    target_table: "quotations",
    target_id: quotation.id,
    details: { storagePath }
  });

  return new Response(JSON.stringify({ ok: true, storagePath }), { headers: { "content-type": "application/json" } });
});
