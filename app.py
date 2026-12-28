from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st

HERE = Path(__file__).parent
CARD, DAY, NIGHT, LOSS = "#0b1e3f", "#29b6f6", "#a855f7", "#ff6b6b"

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
st.markdown(f"""<style>
.stApp {{background:#06152e}}
[data-testid="stSidebar"] {{background:{CARD}}}
[data-testid="stHeader"] {{background:transparent}}
.stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label {{color:#fff}}
[data-baseweb="select"] * {{color:#111 !important}}
.card {{background:{CARD}; border:1px solid #27406b; border-radius:14px; padding:14px 18px; margin-bottom:12px}}
.card span {{color:#9fb0cc; font-size:13px}}
.card b {{display:block; font-size:27px; color:#fff}}
</style>""", unsafe_allow_html=True)

@st.cache_data
def load():
    return pd.read_parquet(HERE / "orders_clean.parquet")

data = load()
st.title("🦉 Zippto Night Owl")
st.caption("Are late-night orders making or losing money? Night = 00:00 to 04:00 IST.")

with st.sidebar:
    if (HERE / "owl.png").exists():
        st.image(str(HERE / "owl.png"), width=90)
    st.header("Filters")
    period = st.radio("Period", ["Since launch (28 Sep)", "All 16 weeks"])
    cities = st.multiselect("City", sorted(data.city.unique()), placeholder="All cities")
    bands = st.multiselect("Hour band", sorted(data.band.unique()), placeholder="All hours")
    weeks = st.multiselect("Week", sorted(data.week.unique().tolist()), format_func=lambda w: f"W{w}",
                           placeholder="All weeks")
    groups = st.multiselect("Experiment group", sorted(data.grp.dropna().unique()), placeholder="Both groups")

df = data[data.launched] if period.startswith("Since") else data
for column, chosen in [("city", cities), ("band", bands), ("week", weeks), ("grp", groups)]:
    if chosen:  # an empty box means "all"
        df = df[df[column].isin(chosen)]
if df.empty:
    st.warning("No orders match these filters.")
    st.stop()
df = df.assign(Time=df.part.str.title())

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

def card(column, label, value, colour="#fff"):
    column.markdown(f'<div class="card"><span>{label}</span><b style="color:{colour}">{value}</b></div>',
                    unsafe_allow_html=True)

def margin_card(column, label, x):
    if x.empty:
        card(column, label, "–")
        return
    m = x.margin.mean()
    card(column, label, f"{'−' if m < 0 else ''}₹{abs(m):,.2f}", LOSS if m < 0 else "#4ade80")

def chart(c):
    st.altair_chart(c.properties(height=330, background=CARD, padding=14)
                    .configure_axis(labelColor="#fff", titleColor="#9fb0cc", gridColor="#27406b")
                    .configure_legend(labelColor="#fff", title=None, orient="top")
                    .configure_view(strokeWidth=0), width="stretch", theme=None)

colour = alt.Color("Time:N", scale=alt.Scale(domain=["Day", "Night"], range=[DAY, NIGHT]))
night, day = df[df.part == "night"], df[df.part == "day"]
total = metrics(df)

c = st.columns(4)
card(c[0], "Orders", f"{total['Orders']:,}")
card(c[1], "Net GMV", f"₹{total['Net GMV (₹)'] / 1e6:,.2f}M")
card(c[2], "Average order value (day + night)", f"₹{total['AOV (₹)']:,.2f}")
card(c[3], "Night share of orders", f"{100 * len(night) / len(df):.2f}%", NIGHT)
c = st.columns(4)
margin_card(c[0], "Night margin per order", night)
margin_card(c[1], "Day margin per order", day)
card(c[2], "Repeat rate (day + night)", f"{total['Repeat rate (%)']:.2f}%")
card(c[3], "On-time (day + night)", f"{total['On-time (%)']:.2f}%")

st.info("**Recommendation:** stop free night delivery. Trial paid nights in Bengaluru and Mumbai; "
        "pause Gurugram and Hyderabad.")

st.subheader("Night against day")
split = pd.DataFrame({part: metrics(x) for part, x in df.groupby("Time")}).T
st.dataframe(split.style.format(fmt), width="stretch")

left, right = st.columns(2)
with left:
    st.subheader("Orders by week")
    weekly = df.groupby(["week", "Time"]).size().reset_index(name="Orders")
    chart(alt.Chart(weekly).mark_line(point=True, strokeWidth=3).encode(
        x=alt.X("week:O", title="Week", axis=alt.Axis(labelAngle=0)), y="Orders:Q", color=colour,
        tooltip=["week", "Time", alt.Tooltip("Orders:Q", format=",")]))
with right:
    st.subheader("Margin per order by city (₹)")
    by_city = df.groupby(["city", "Time"]).margin.mean().reset_index()
    base = alt.Chart(by_city).encode(
        x=alt.X("city:N", title=None, axis=alt.Axis(labelAngle=0)), xOffset="Time:N",
        y=alt.Y("margin:Q", title="₹ per order"), color=colour,
        tooltip=["city", "Time", alt.Tooltip("margin:Q", format=".2f")])
    chart(base.mark_bar())
    st.caption("Bars below zero are losses.")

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
