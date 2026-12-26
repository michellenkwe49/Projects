
import pickle

import altair as alt
import pandas as pd
import streamlit as st

from invoice_parser import parse_invoice, review_features

st.set_page_config(page_title="Invoice dashboard", layout="wide")
# hide Streamlit's "Running..." indicator in the top corner
st.markdown("<style>[data-testid='stStatusWidget'] {display: none;}</style>",
            unsafe_allow_html=True)
MONEY = st.column_config.NumberColumn(format="$ %.2f")


@st.cache_resource(show_spinner=False)
def load_model():
    with open("review_model.pkl", "rb") as f:
        return pickle.load(f)


def score(features):
    saved = load_model()
    return saved["model"].predict_proba(features[saved["features"]].fillna(-1))[:, 1]


@st.cache_data(show_spinner=False)
def load_data():
    """Parse every invoice from its OCR text and score every line item."""
    raw = pd.concat([pd.read_csv(f"batch1_{i}.csv") for i in (1, 2, 3)], ignore_index=True)
    raw = raw.drop_duplicates().reset_index(drop=True)
    headers, frames = [], []
    for file, text in zip(raw["File Name"], raw["OCRed Text"]):
        header, items = parse_invoice(text)
        headers.append({"file": file, **header, "ocr_text": text})
        if items:
            frames.append(review_features(items).assign(file=file))
    invoices = pd.DataFrame(headers)
    items = pd.concat(frames, ignore_index=True)
    items["review_score"] = score(items)
    items["needs_review"] = items["review_score"] >= 0.5
    invoices["date"] = pd.to_datetime(invoices["invoice_date"], format="%m/%d/%Y", errors="coerce")
    per_file = items.groupby("file").agg(items=("pos", "count"), flagged=("needs_review", "sum"))
    invoices = invoices.join(per_file, on="file")
    invoices[["items", "flagged"]] = invoices[["items", "flagged"]].fillna(0).astype(int)
    invoices[["seller", "client"]] = invoices[["seller", "client"]].fillna("Not found")
    words = items.groupby("file")["description"].agg(" ".join)
    invoices["search"] = (invoices["invoice_number"].fillna("") + " " + invoices["seller"] + " "
                          + invoices["client"] + " " + invoices["file"].map(words).fillna("")).str.lower()
    return invoices, items


def barh(series, label):
    data = pd.DataFrame({"name": series.index.astype(str), "value": series.values})
    chart = alt.Chart(data).mark_bar().encode(
        x=alt.X("value:Q", title=label),
        y=alt.Y("name:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)))
    st.altair_chart(chart.properties(height=320))


@st.cache_data(show_spinner=False)
def load_results():
    return pd.read_csv("model_metrics.csv").round(3), pd.read_csv("item_evaluation.csv")


def item_table(items):
    st.dataframe(
        items[["description", "quantity_pred", "gross_pred", "review_score", "needs_review"]],
        hide_index=True,
        column_config={"quantity_pred": "Quantity", "gross_pred": MONEY,
                       "review_score": st.column_config.ProgressColumn(
                           "Review score", min_value=0.0, max_value=1.0, format="%.2f"),
                       "needs_review": "Needs review", "description": "Description"})


with st.spinner("Loading your dashboard..."):
    invoices, items = load_data()

# ---------- filters ----------
st.sidebar.header("Filter invoices")
word = st.sidebar.text_input("Search seller, client, product or number",
                             placeholder="e.g. wine, Kim Ltd")
years = st.sidebar.multiselect("Year", sorted(invoices["date"].dt.year.dropna().astype(int).unique()))
low = st.sidebar.number_input("Minimum total ($)", min_value=0.0, value=0.0, step=100.0)
high = st.sidebar.number_input("Maximum total ($), 0 = no limit", min_value=0.0, value=0.0, step=100.0)
only_flagged = st.sidebar.checkbox("Only invoices with items to review")

view = invoices
if word.strip():
    view = view[view["search"].str.contains(word.strip().lower(), regex=False)]
if years:
    view = view[view["date"].dt.year.isin(years)]
if low > 0:
    view = view[view["total"] >= low]
if high > 0:
    view = view[view["total"] <= high]
if only_flagged:
    view = view[view["flagged"] > 0]
view_items = items[items["file"].isin(view["file"])]
st.sidebar.caption(f"{len(view)} of {len(invoices)} invoices shown")

# ---------- page ----------
st.title("Invoice and receipt dashboard")
overview, find, review, check, model_tab = st.tabs(
    ["Overview", "Find an invoice", "Review queue", "Check new text", "Model results"])

with overview:
    if view.empty:
        st.info("No invoices match these filters. Clear a filter in the sidebar.")
    else:
        c = st.columns(5)
        c[0].metric("Invoices", f"{len(view):,}")
        c[1].metric("Total value", f"$ {view['total'].sum():,.0f}")
        c[2].metric("VAT", f"$ {view['tax'].sum():,.0f}")
        c[3].metric("Typical (median) invoice", f"$ {view['total'].median():,.2f}")
        c[4].metric("Items to review", f"{int(view['flagged'].sum()):,}")
        unread = int(view["total"].isna().sum())
        if unread:
            st.caption(f"{unread} invoice(s) have a total that could not be read and are left out of the money figures.")

        st.subheader("Invoice value by year")
        yearly = view.dropna(subset=["date"]).groupby(view["date"].dt.year)["total"].sum()
        yearly.index = yearly.index.astype(int).astype(str)
        st.bar_chart(yearly, height=300)

        left, right = st.columns(2)
        with left:
            st.subheader("Top 10 sellers by value")
            barh(view.groupby("seller")["total"].sum().nlargest(10), "Total ($)")
        with right:
            st.subheader("Top 10 clients by value")
            barh(view.groupby("client")["total"].sum().nlargest(10), "Total ($)")

        st.subheader("Invoice sizes")
        bands = pd.cut(view["total"], [0, 100, 500, 1000, 5000, 20000, float("inf")],
                       labels=["Up to 100", "100 to 500", "500 to 1,000", "1,000 to 5,000",
                               "5,000 to 20,000", "Over 20,000"])
        barh(bands.value_counts(sort=False), "Number of invoices")

@st.fragment
def find_tab(view, items):
    if view.empty:
        st.info("No invoices match these filters. Clear a filter in the sidebar.")
    else:
        table = view.sort_values("date", ascending=False)
        columns = ["date", "invoice_number", "seller", "client", "total", "items", "flagged"]
        st.dataframe(table[columns], hide_index=True, column_config={
            "date": st.column_config.DateColumn("Date"), "invoice_number": "Invoice number",
            "seller": "Seller", "client": "Client", "total": MONEY, "items": "Items",
            "flagged": "Items to review"})
        st.download_button("Download this list (CSV)", table[columns].to_csv(index=False),
                           "invoices.csv", "text/csv")

        labels = {f"{r.invoice_number} | {r.seller} to {r.client} | $ {r.total:,.2f}": r.file
                  for r in table.itertuples()}
        picked = st.selectbox("Open an invoice (click and type a name to search)", list(labels))
        chosen = labels[picked]
        inv = table[table["file"] == chosen].iloc[0]
        st.subheader(f"Invoice {inv['invoice_number']}")
        left, right = st.columns(2)
        left.write(f"**Seller:** {inv['seller']}")
        left.write(f"**Client:** {inv['client']}")
        left.write(f"**Date:** {inv['invoice_date']}")
        right.write(f"**Before VAT:** $ {inv['subtotal']:,.2f}")
        right.write(f"**VAT:** $ {inv['tax']:,.2f}")
        right.write(f"**Total:** $ {inv['total']:,.2f}")
        item_table(items[items["file"] == chosen])
        with st.expander("Show the original OCR text"):
            st.write(inv["ocr_text"])


with find:
    find_tab(view, items)

@st.fragment
def review_tab(view, view_items):
    st.write("Line items the model thinks a person should check, highest score first.")
    cutoff = st.slider("Show items with a review score of at least", 0.5, 1.0, 0.5, 0.05)
    queue = view_items[view_items["review_score"] >= cutoff].merge(
        view[["file", "invoice_number", "seller"]], on="file")
    queue = queue.sort_values("review_score", ascending=False)
    queue = queue[["invoice_number", "seller", "description", "quantity_pred",
                   "gross_pred", "review_score"]]
    st.metric("Items in the queue", f"{len(queue):,}")
    st.dataframe(queue, hide_index=True, column_config={
        "invoice_number": "Invoice number", "seller": "Seller", "description": "Description",
        "quantity_pred": "Quantity", "gross_pred": MONEY, "review_score": "Review score"})
    st.download_button("Download review queue (CSV)", queue.to_csv(index=False),
                       "review_queue.csv", "text/csv")
    st.caption("To open one, type its invoice number into the sidebar search, then go to Find an invoice.")


with review:
    review_tab(view, view_items)

@st.fragment
def check_tab():
    text = st.text_area("Paste the full OCR text of one invoice", height=200)
    if st.button("Analyse invoice"):
        header, found = parse_invoice(text)
        if not found:
            st.warning("No line items found. Paste the whole text, from 'Invoice no' to the summary.")
        else:
            for key, value in header.items():
                shown = "not found" if pd.isna(value) else value
                st.write(f"**{key.replace('_', ' ').capitalize()}:** {shown}")
            features = review_features(found)
            features["review_score"] = score(features)
            features["needs_review"] = features["review_score"] >= 0.5
            item_table(features)


with check:
    check_tab()

with model_tab:
    st.write("These figures cover the whole dataset and do not change with the filters.")
    st.subheader("Review model scores on unseen invoices")
    metrics, ev = load_results()
    st.dataframe(metrics, hide_index=True)
    st.subheader("Extraction accuracy by item")
    c = st.columns(3)
    c[0].metric("Quantity exact match", f"{ev['quantity_ok'].mean():.1%}")
    c[1].metric("Gross price exact match", f"{ev['price_ok'].mean():.1%}")
    c[2].metric("Descriptions at least 90% similar", f"{(ev['similarity'] >= 0.9).mean():.1%}")
    st.caption("Dashboard figures come from the parsed OCR text, so they carry these error rates. "
               "Some invoices shown were used to train the review model.")
