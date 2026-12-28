from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")

@st.cache_data
def load():
    return pd.read_parquet(Path(__file__).parent / "orders_clean.parquet")

data = load()
st.title("🦉 Zippto Night Owl")
st.caption("Are late-night orders making or losing money? Night = 00:00 to 04:00 IST.")

with st.sidebar:
    st.header("Filters")
    period = st.radio("Period", ["Since launch (28 Sep)", "All 16 weeks"])
    cities = st.multiselect("City", sorted(data.city.unique()))
    bands = st.multiselect("Hour band", sorted(data.band.unique()))
    weeks = st.multiselect("Week", sorted(data.week.unique().tolist()), format_func=lambda w: f"W{w}")
    groups = st.multiselect("Experiment group", sorted(data.grp.dropna().unique()))

df = data[data.launched] if period.startswith("Since") else data
for column, chosen in [("city", cities), ("band", bands), ("week", weeks), ("grp", groups)]:
    if chosen:  # an empty box means "all"
        df = df[df[column].isin(chosen)]
if df.empty:
    st.warning("No orders match these filters.")
    st.stop()

def metrics(x):
    per_customer = x.groupby("customer").size()
    return {
        "Orders": len(x),
        "Net GMV (₹)": x.gmv.sum() - x.refund.sum(),
        "AOV (₹)": x.gmv.mean(),
        "Margin per order (₹)": x.margin.mean(),
        "Repeat rate (%)": 100 * (per_customer >= 2).mean(),
        "On-time (%)": 100 * x.on_time.mean(),
    }

fmt = {"Orders": "{:,.0f}", "Net GMV (₹)": "{:,.0f}", "AOV (₹)": "{:,.2f}",
       "Margin per order (₹)": "{:,.2f}", "Repeat rate (%)": "{:.2f}", "On-time (%)": "{:.2f}"}

for col, (name, value) in zip(st.columns(6), metrics(df).items()):
    col.metric(name, fmt[name].format(value))

st.subheader("Night against day")
split = pd.DataFrame({part.title(): metrics(x) for part, x in df.groupby("part")}).T
st.dataframe(split.style.format(fmt), width="stretch")
st.info("Recommendation: stop free night delivery. Trial paid nights in Bengaluru and Mumbai; "
        "pause Gurugram and Hyderabad.")

left, right = st.columns(2)
with left:
    st.subheader("Orders by week")
    weekly = df.groupby(["week", "part"]).size().unstack()
    st.line_chart(weekly)
with right:
    st.subheader("Margin per order by city (₹)")
    st.bar_chart(df.groupby(["city", "part"]).margin.mean().unstack(), stack=False)

st.subheader("Drill down: city → store → hour band")
def table(x, by):
    return pd.DataFrame({key: metrics(g) for key, g in x.groupby(by)}).T.style.format(fmt)

st.dataframe(table(df, "city"), width="stretch")
city = st.selectbox("Choose a city to see its stores", sorted(df.city.unique()))
in_city = df[df.city == city]
st.dataframe(table(in_city, "store_id"), width="stretch")
store = st.selectbox("Choose a store to see its hour bands", sorted(in_city.store_id.unique()))
st.dataframe(table(in_city[in_city.store_id == store], "band"), width="stretch")
st.caption("Margin = 22% of (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost "
           "(₹2,300 per store-night, shared across that night's orders). Refunds are deducted from "
           "Net GMV only. Before launch there was no night delivery.")
