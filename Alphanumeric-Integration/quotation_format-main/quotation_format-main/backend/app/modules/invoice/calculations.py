from decimal import Decimal, ROUND_HALF_UP

TWO_PLACES = Decimal("0.01")

def money(value):
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

def calculate_invoice(items, company_state_code, place_state_code, round_grand=True):
    subtotal = Decimal("0")
    cgst = Decimal("0")
    sgst = Decimal("0")
    igst = Decimal("0")
    breakdown = {}
    is_same_state = str(company_state_code).strip() == str(place_state_code).strip()

    normalized = []
    for item in items:
        quantity = Decimal(str(item["quantity"]))
        unit_price = Decimal(str(item["unit_price"]))
        discount = Decimal(str(item.get("discount", 0)))
        gst_rate = Decimal(str(item.get("gst_rate", 18)))
        line_total = money(quantity * unit_price)
        taxable = money(line_total - (line_total * discount / Decimal("100")))
        subtotal += taxable

        if is_same_state:
            cgst_part = money(taxable * (gst_rate / Decimal("200")))
            sgst_part = money(taxable * (gst_rate / Decimal("200")))
            igst_part = Decimal("0")
            cgst += cgst_part
            sgst += sgst_part
        else:
            igst_part = money(taxable * gst_rate / Decimal("100"))
            cgst_part = Decimal("0")
            sgst_part = Decimal("0")
            igst += igst_part

        key = gst_rate
        if key not in breakdown:
            breakdown[key] = {"taxable": Decimal("0"), "cgst": Decimal("0"), "sgst": Decimal("0"), "igst": Decimal("0")}
        breakdown[key]["taxable"] += taxable
        breakdown[key]["cgst"] += cgst_part
        breakdown[key]["sgst"] += sgst_part
        breakdown[key]["igst"] += igst_part
        normalized.append({**item, "line_total": line_total, "taxable": taxable,
                           "cgst": cgst_part, "sgst": sgst_part, "igst": igst_part})

    subtotal = money(subtotal)
    total_gst = money(cgst + sgst + igst)
    raw_total = subtotal + total_gst
    grand_total = money(raw_total)
    round_off = money(grand_total - raw_total)
    return {
        "items": normalized,
        "subtotal": subtotal,
        "cgst": money(cgst),
        "sgst": money(sgst),
        "igst": money(igst),
        "total_gst": total_gst,
        "round_off": round_off,
        "grand_total": grand_total,
        "gst_breakdown": [
            {"gst_rate": rate, "taxable": money(v["taxable"]), "cgst": money(v["cgst"]),
             "sgst": money(v["sgst"]), "igst": money(v["igst"])}
            for rate, v in sorted(breakdown.items())
        ],
    }

_ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
         "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
         "Seventeen", "Eighteen", "Nineteen"]
_tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

def _under_thousand(n):
    words = []
    if n >= 100:
        words.append(_ones[n // 100] + " Hundred")
        n %= 100
    if n >= 20:
        words.append(_tens[n // 10])
        n %= 10
    if n:
        words.append(_ones[n])
    return " ".join(words)

def _under_billion(n):
    parts = []
    for scale, label in ((10000000, "Crore"), (100000, "Lakh"), (1000, "Thousand")):
        if n >= scale:
            parts.append(_under_thousand(n // scale) + " " + label)
            n %= scale
    if n:
        parts.append(_under_thousand(n))
    return " ".join(parts)

def amount_to_words(amount):
    value = money(amount)
    whole = int(value)
    paise = int((value - Decimal(whole)) * 100)
    result = (_under_billion(whole) if whole else "Zero") + " Rupees"
    if paise:
        result += " and " + _under_thousand(paise) + " Paise"
    return result + " Only"
