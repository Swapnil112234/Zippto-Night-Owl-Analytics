from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st

PANEL, DAY, NIGHT, BAD = "#0b1e3f", "#29b6f6", "#a855f7", "#ff6b6b"
USERS = {"control": 20902, "free_delivery": 21098}  # assigned users

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
st.markdown(f"""<style>
.stApp {{background:#06152e}} [data-testid="stHeader"] {{background:transparent}}
.stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp label,.stApp li,.stApp summary {{color:#fff}}
[data-baseweb="select"] * {{color:#111 !important}}
[data-baseweb="tab"] p {{font-size:17px; font-weight:600}}
.fact {{background:{PANEL}; border-left:5px solid; border-radius:10px; padding:14px 18px; margin-bottom:12px}}
.fact span {{color:#9fb0cc; font-size:13px}} .fact b {{display:block; font-size:28px; color:#fff}}
</style>""", unsafe_allow_html=True)

@st.cache_data
def load():
    d = pd.read_parquet(Path(__file__).parent / "orders_clean.parquet")
    d["Time"] = d.part.str.title()
    return d

data = load()
st.title("🦉 Should Zippto keep delivering at night?")
st.caption("Night = 00:00 to 04:00 IST · Night delivery launched 28 September 2026")

with st.expander("🔎 Filters (an empty box means all)"):
    c = st.columns(5)
    period = c[0].selectbox("Period", ["Since launch", "All 16 weeks"])
    cities = c[1].multiselect("City", sorted(data.city.unique()))
    bands = c[2].multiselect("Hour band", sorted(data.band.unique()))
    weeks = c[3].multiselect("Week", sorted(data.week.unique().tolist()), format_func=lambda w: f"W{w}")
    groups = c[4].multiselect("Experiment group", sorted(data.grp.dropna().unique()))

df = data[data.launched] if period == "Since launch" else data
for column, chosen in [("city", cities), ("band", bands), ("week", weeks), ("grp", groups)]:
    if chosen:
        df = df[df[column].isin(chosen)]
if df.empty:
    st.warning("No orders match these filters.")
    st.stop()

def rupees(x):
    return f"{'−' if x < 0 else ''}₹{abs(x):,.2f}"

def fact(col, label, value, colour):
    col.markdown(f'<div class="fact" style="border-color:{colour}"><span>{label}</span><b>{value}</b></div>',
                 unsafe_allow_html=True)

def metrics(x):
    return {"Orders": len(x), "Net GMV (₹)": x.gmv.sum() - x.refund.sum(), "AOV (₹)": x.gmv.mean(),
            "Margin per order (₹)": x.margin.mean(),
            "Repeat rate (%)": 100 * (x.groupby("customer").size() >= 2).mean(),
            "On-time (%)": 100 * x.on_time.mean()}

FMT = {"Orders": "{:,.0f}", "Net GMV (₹)": "{:,.0f}", "AOV (₹)": "{:,.2f}",
       "Margin per order (₹)": "{:,.2f}", "Repeat rate (%)": "{:.2f}", "On-time (%)": "{:.2f}"}

def table(x, by):
    rows = {key: metrics(g) for key, g in x.groupby(by)}
    st.dataframe(pd.DataFrame(rows).T.style.format(FMT), width="stretch")

def chart(c, height=320):
    st.altair_chart(c.properties(height=height, background=PANEL, padding={"left": 14, "right": 14, "top": 14, "bottom": 14})
                    .configure_axis(labelColor="#fff", titleColor="#9fb0cc", gridColor="#27406b")
                    .configure_legend(labelColor="#fff", title=None, orient="top")
                    .configure_view(strokeWidth=0), width="stretch", theme=None)

SCALE = alt.Scale(domain=["Day", "Night"], range=[DAY, NIGHT])
night, day = df[df.part == "night"], df[df.part == "day"]

verdict, where, why, offer, explore = st.tabs(
    ["1 · The verdict", "2 · Which cities", "3 · Why it loses", "4 · Free delivery", "5 · Explore"])

with verdict:
    c = st.columns(3)
    fact(c[0], "Margin per night order", rupees(night.margin.mean()) if len(night) else "–", BAD)
    fact(c[1], "Margin per day order", rupees(day.margin.mean()) if len(day) else "–", DAY)
    fact(c[2], "Night share of orders", f"{100 * len(night) / len(df):.2f}%", NIGHT)
    st.info("**Decision:** stop free night delivery. Trial paid nights in Bengaluru and Mumbai; "
            "pause Gurugram and Hyderabad.")
    st.subheader("Night against day")
    table(df, "Time")
    weekly = df.groupby(["week", "Time"]).size().reset_index(name="Orders")
    st.subheader("Orders each week")
    chart(alt.Chart(weekly).mark_area(opacity=0.75).encode(
        x=alt.X("week:O", title="Week", axis=alt.Axis(labelAngle=0)), y=alt.Y("Orders:Q", stack=None),
        color=alt.Color("Time:N", scale=SCALE), tooltip=["week", "Time", "Orders"]))

with where:
    st.subheader("Night margin per order, by city")
    if len(night):
        by_city = night.groupby("city").margin.mean().reset_index()
        chart(alt.Chart(by_city).mark_circle(size=420, color=BAD, opacity=1).encode(
            x=alt.X("margin:Q", title="₹ per order (left of zero is a loss)", scale=alt.Scale(zero=True)),
            y=alt.Y("city:N", title=None, sort="-x"), tooltip=["city", alt.Tooltip("margin:Q", format=".2f")]))
    else:
        st.write("No night orders in this selection.")
    table(df, "city")

with why:
    st.subheader("Where one order's money goes")
    st.caption("Fixed figures since launch, all cities. Filters do not change this chart.")
    costs = pd.DataFrame([(t, k, v) for t, values in
                          {"Day": [34.81, 7.00, 0.00], "Night": [58.00, 7.00, 70.23]}.items()
                          for k, v in zip(["Rider", "Packaging", "Night store"], values)],
                         columns=["Time", "Cost", "Rupees"])
    chart(alt.Chart(costs).mark_bar().encode(
        y=alt.Y("Time:N", title=None), x=alt.X("Rupees:Q", title="Cost per order (₹)"),
        color=alt.Color("Cost:N", scale=alt.Scale(range=["#f59e0b", "#94a3b8", BAD])),
        tooltip=["Time", "Cost", "Rupees"]), 220)
    c = st.columns(2)
    fact(c[0], "Money Zippto keeps per night order, before these costs", "₹113.71", NIGHT)
    fact(c[1], "Money Zippto keeps per day order, before these costs", "₹138.99", DAY)
    st.write("A night store needs about 47 orders a night to break even. The average is about 33.")

with offer:
    st.subheader("Did free delivery create a habit?")
    st.caption("All assigned users since launch. Filters do not apply here.")
    trial = data[data.launched & (data.part == "night")]
    per = {g: (trial.grp == g).sum() / n for g, n in USERS.items()}
    c = st.columns(3)
    fact(c[0], "Control: night orders per user", f"{per['control']:.4f}", DAY)
    fact(c[1], "Free delivery: night orders per user", f"{per['free_delivery']:.4f}", NIGHT)
    fact(c[2], "Average lift", f"{100 * (per['free_delivery'] / per['control'] - 1):.2f}%", NIGHT)
    w = trial.groupby(["week", "grp"]).size().unstack()
    lift = (100 * ((w.free_delivery / USERS["free_delivery"]) / (w.control / USERS["control"]) - 1)
            ).rename("lift").reset_index()
    chart(alt.Chart(lift).mark_bar(color=NIGHT).encode(
        x=alt.X("week:O", title="Week", axis=alt.Axis(labelAngle=0)), y=alt.Y("lift:Q", title="Lift %"),
        tooltip=["week", alt.Tooltip("lift:Q", format=".1f")]))
    st.write("The lift faded to about zero by week 16. Total margin per user fell ₹7.07 before store cost "
             "(95% CI ₹1.90 to ₹12.25).")

with explore:
    st.subheader("City → store → hour band")
    city = st.selectbox("City", sorted(df.city.unique()))
    inside = df[df.city == city]
    table(inside, "store_id")
    store = st.selectbox("Store", sorted(inside.store_id.unique()))
    table(inside[inside.store_id == store], "band")
    st.caption("Margin = 22% of (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost. "
               "Refunds are deducted from Net GMV only.")
