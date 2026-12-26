"""Invoice parser shared by the app. Same rules as the notebook."""
import re

import numpy as np
import pandas as pd

def to_number(x):
    s = re.sub(r"[\s$%]", "", str(x)).replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return np.nan

NAME = r"[A-Z][A-Za-z']+"
COMPANY = rf"(?:{NAME}, {NAME} and {NAME}|{NAME} and Sons|{NAME}-{NAME}|{NAME} (?:PLC|Inc|LLC|Ltd|Group))"
MONEY = r"\d{1,3}(?: \d{3})*,\d{2}"
INT = r"\d{1,3}(?: \d{3})*"          # a number whose decimals were lost by the OCR, e.g. 227
GINT = r"\d{2,3}(?: \d{3})*"         # same for the gross column (2+ digits, so a row number is never mistaken for it)
MONEY_FULL = re.compile(rf"^{MONEY}$")
# one line item ends with:  qty each net_price [net_worth] VAT% [gross_worth]; damaged numbers are allowed
ROW = re.compile(rf"(\d+,\d{{2}})\s+each\s+({MONEY}|{INT})(?:\s+({MONEY}|{INT}))?\s+(\d+)%(?:\s+({MONEY}|{GINT}))?(?=\s|$)")
TOK = rf"(?:{MONEY}|{INT})"
TOTAL = re.compile(rf"Total\s*\$?\s*({TOK})\s*\$?\s*({TOK})\s*\$?\s*({TOK})")
SUMMARY = re.compile(rf"SUMMARY.*?Gross\s+worth\s+\d+%\s+({TOK})\s+({TOK})\s+({TOK})")


def money(tok):
    """Accept only well-formed amounts; damaged ones return None and are repaired below."""
    return to_number(tok) if tok is not None and MONEY_FULL.match(tok) else None


def repair_row(q, net_price, net_worth, gross, vat):
    """Fix damaged OCR numbers using the invoice arithmetic.

    qty x net price = net worth   and   net worth x (1 + VAT) = gross worth.
    If exactly one number breaks these rules, it is the damaged one.
    """
    fixed = 0
    if net_worth is None and net_price is not None:
        net_worth, fixed = round(q * net_price, 2), fixed + 1
    if net_price is None and net_worth is not None and q:
        net_price, fixed = round(net_worth / q, 2), fixed + 1
    if gross is None and net_worth is not None:
        gross, fixed = round(net_worth * (1 + vat / 100), 2), fixed + 1
    if net_worth is None and gross is not None:
        net_worth, fixed = round(gross / (1 + vat / 100), 2), fixed + 1
    if q and None not in (net_price, net_worth, gross):
        nw_ok = abs(q * net_price - net_worth) <= 0.02
        gw_ok = abs(net_worth * (1 + vat / 100) - gross) <= 0.02
        if nw_ok and not gw_ok:
            gross, fixed = round(net_worth * (1 + vat / 100), 2), fixed + 1
        elif not nw_ok and gw_ok:
            net_price, fixed = round(net_worth / q, 2), fixed + 1
        elif not nw_ok and not gw_ok and abs(q * net_price * (1 + vat / 100) - gross) <= 0.02:
            net_worth, fixed = round(q * net_price, 2), fixed + 1
    return net_price, net_worth, gross, fixed

def first(pattern, text):
    m = re.search(pattern, text)
    return m.group(1) if m else None

def parse_invoice(text):
    text = " ".join(text.split())
    names = re.search(rf"Seller:\s*Client:\s*({COMPANY})\s+({COMPANY})", text)
    summary = TOTAL.search(text) or SUMMARY.search(text)
    header = {
        "invoice_number": first(r"Invoice no:\s*(\d+)", text),
        "invoice_date": first(r"Date of issue:\s*(\d{2}/\d{2}/\d{4})", text),
        "seller": names.group(1) if names else None,
        "client": names.group(2) if names else None,
        "subtotal": money(summary.group(1)) if summary else np.nan,
        "tax": money(summary.group(2)) if summary else np.nan,
        "total": money(summary.group(3)) if summary else np.nan}
    for key in ("subtotal", "tax", "total"):
        if header[key] is None:
            header[key] = np.nan

    table = re.search(r"Gross\s+worth\s+(.*?)\s*SUMMARY", text)
    body = table.group(1) if table else ""
    rows = list(ROW.finditer(body))
    items, start, end = [], [], 0
    for k, m in enumerate(rows):
        gap = body[end:m.start()].strip()
        found = True
        if k == 0:
            start = [gap]
        else:
            # split "end of previous item  <row number>  start of this item"
            marks = list(re.finditer(rf"(?<!\S){k + 1}\.?(?!\S)", gap))
            if marks:
                items[-1]["description"] += " " + gap[:marks[-1].start()].strip()
                start = [gap[marks[-1].end():].strip()]
            else:
                found = False
                start = [gap]
        q, vat = to_number(m.group(1)), int(m.group(4))
        net_price, net_worth, gross, fixed = repair_row(
            q, money(m.group(2)), money(m.group(3)), money(m.group(5)), vat)
        items.append({"pos": k, "description": start[0], "quantity": q,
                      "net": np.nan if net_worth is None else net_worth,
                      "gross": np.nan if gross is None else gross,
                      "row_number_found": int(found), "repaired": fixed})
        end = m.end()
    if items:
        items[-1]["description"] += " " + body[end:].strip()
    unknown = [it for it in items if np.isnan(it["gross"])]
    if len(unknown) == 1 and not np.isnan(header["total"]):
        known = sum(it["gross"] for it in items if not np.isnan(it["gross"]))
        unknown[0]["gross"] = round(header["total"] - known, 2)
        unknown[0]["repaired"] += 1
    for it in items:
        it["description"] = re.sub(r"^1\.\s+", "", " ".join(it["description"].split()))
    return header, items



def review_features(items):
    """Model inputs for the parsed line items of ONE invoice."""
    f = pd.DataFrame(items).rename(columns={"quantity": "quantity_pred", "gross": "gross_pred"})
    d = f["description"]
    f["n_chars"] = d.str.len()
    f["n_words"] = d.str.split().str.len()
    f["n_digits"] = d.str.count(r"\d")
    f["ends_with_number"] = d.str.contains(r"\s\d{1,2}$").astype(int)
    f["items_on_invoice"] = len(f)
    return f
