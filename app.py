from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
USERS = {"control": 20902, "free_delivery": 21098}  # assigned users, experiment_assignment.csv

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
    st.caption("An empty box means all.")

df = data[data.launched] if period.startswith("Since") else data
for column, chosen in [("city", cities), ("band", bands), ("week", weeks), ("grp", groups)]:
    if chosen:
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

FMT = {"Orders": "{:,.0f}", "Net GMV (₹)": "{:,.0f}", "AOV (₹)": "{:,.2f}",
       "Margin per order (₹)": "{:,.2f}", "Repeat rate (%)": "{:.2f}", "On-time (%)": "{:.2f}"}

def table(x, by):
    rows = {key: metrics(group) for key, group in x.groupby(by)}
    return pd.DataFrame(rows).T.style.format(FMT)

night, day = df[df.part == "night"], df[df.part == "day"]
money = lambda x: "–" if x.empty else f"{'−' if x.margin.mean() < 0 else ''}₹{abs(x.margin.mean()):,.2f}"
all_values = metrics(df)
top = [("Orders", f"{len(df):,}"), ("Net GMV", f"₹{all_values['Net GMV (₹)'] / 1e6:,.2f}M"),
       ("Night share", f"{100 * len(night) / len(df):.2f}%"),
       ("Night margin / order", money(night)), ("Day margin / order", money(day)),
       ("On-time", f"{all_values['On-time (%)']:.2f}%")]
for col, (name, value) in zip(st.columns(6), top):
    col.metric(name, value)

st.info("**Recommendation:** stop free night delivery. Trial paid nights in Bengaluru and Mumbai; "
        "pause Gurugram and Hyderabad.")

overview, economics, experiment, drill = st.tabs(["Overview", "Unit economics", "Experiment", "Drill down"])

with overview:
    st.subheader("Night against day")
    st.dataframe(table(df, "part"), width="stretch")
    left, right = st.columns(2)
    left.subheader("Orders by week")
    left.line_chart(df.groupby(["week", "part"]).size().unstack())
    right.subheader("Net GMV by city (₹)")
    right.bar_chart(df.assign(net=df.gmv - df.refund).groupby("city").net.sum(), horizontal=True)

with economics:
    st.subheader("Margin per order by city (₹)")
    st.bar_chart(df.groupby(["city", "part"]).margin.mean().unstack(), stack=False)
    st.subheader("Margin per order by city and hour band (₹)")
    grid = df.pivot_table(index="city", columns="band", values="margin", aggfunc="mean")
    st.dataframe(grid.style.format("{:,.2f}", na_rep="–"), width="stretch")
    st.caption("Margin = 22% of (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost "
               "(₹2,300 per store-night, shared across that night's orders). Refunds are not deducted.")

with experiment:
    st.subheader("Free delivery against control")
    st.caption("All assigned users since launch. Sidebar filters do not apply to this tab.")
    trial = data[data.launched & (data.part == "night")]
    per_user = pd.Series({g: (trial.grp == g).sum() / n for g, n in USERS.items()})
    a, b, c = st.columns(3)
    a.metric("Control: night orders per user", f"{per_user['control']:.4f}")
    b.metric("Free delivery: night orders per user", f"{per_user['free_delivery']:.4f}")
    c.metric("Lift", f"{100 * (per_user['free_delivery'] / per_user['control'] - 1):.2f}%")
    weekly = trial.groupby(["week", "grp"]).size().unstack()
    lift = 100 * ((weekly.free_delivery / USERS["free_delivery"]) / (weekly.control / USERS["control"]) - 1)
    st.subheader("Lift by week (%)")
    st.line_chart(lift.rename("Lift %"))
    st.write("The lift fades from 36.6% in week 9 to about zero in week 16, so the average overstates "
             "the lasting effect. The margin and significance tests are in the report.")

with drill:
    st.subheader("City → store → hour band")
    st.dataframe(table(df, "city"), width="stretch")
    city = st.selectbox("Choose a city to see its stores", sorted(df.city.unique()))
    in_city = df[df.city == city]
    st.dataframe(table(in_city, "store_id"), width="stretch")
    store = st.selectbox("Choose a store to see its hour bands", sorted(in_city.store_id.unique()))
    st.dataframe(table(in_city[in_city.store_id == store], "band"), width="stretch")
