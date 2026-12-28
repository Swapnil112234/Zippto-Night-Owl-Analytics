
App
 · PY
from pathlib import Path
import base64
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
 
HERE = Path(__file__).parent
BG, CARD, DAY, NIGHT, LOSS, MUTED = "#06152e", "#0b1e3f", "#29b6f6", "#a855f7", "#ff6b6b", "#9fb0cc"
COLORS = {"Day": DAY, "Night": NIGHT}
USERS = {"control": 20902, "free_delivery": 21098}  # from experiment_assignment.csv
 
st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
st.markdown(f"""<style>
.stApp {{background:{BG}; color:#fff}}
[data-testid="stSidebar"] {{background:{CARD}}}
[data-testid="stSidebar"] *, h1, h2, h3, p, label, li {{color:#fff}}
[data-baseweb="select"] *, [data-testid="stDateInput"] input {{color:#111 !important}}
[data-testid="stHeader"] {{background:transparent}}
.hero {{background:linear-gradient(100deg,#1b1450,#4c1d95); border-radius:18px; padding:22px 28px; margin-bottom:14px}}
.hero b {{font-size:44px}}
.card {{background:{CARD}; border:1px solid #27406b; border-radius:14px; padding:16px 18px; margin-bottom:12px}}
.card span {{color:{MUTED}; font-size:13px}} .card div {{font-size:28px; font-weight:700}}
.card small {{color:{DAY}}}
.verdict {{background:{CARD}; border-radius:14px; border-top:5px solid; padding:16px 18px; min-height:175px}}
.verdict span {{color:{MUTED}; font-size:14px}} .verdict div {{font-size:36px; font-weight:800}}
.verdict p {{font-size:14px; margin:0}}
.vs {{width:100%; border:0}} .vs td, .vs th {{border:0 !important; padding:2px 0; text-align:left; width:50%}}
.vs th {{font-size:24px; color:#fff}}
</style>""", unsafe_allow_html=True)
 
@st.cache_data
def load():
    d = pd.read_parquet(HERE / "orders_clean.parquet")
    d["date"] = pd.to_datetime(d["date"])
    d["Time"] = d.part.str.title()
    return d
 
data = load()
 
def rupees(x, places=0):
    return f"{'−' if x < 0 else ''}₹{abs(x):,.{places}f}"
 
def card(col, label, value, note=""):
    col.markdown(f'<div class="card"><span>{label}</span><div>{value}</div><small>{note}</small></div>',
                 unsafe_allow_html=True)
 
def show(fig, height=360, title=None):
    fig.update_layout(template="plotly_dark", paper_bgcolor=CARD, plot_bgcolor=CARD, height=height,
                      title=title, margin=dict(l=20, r=20, t=55, b=20), legend_title_text="")
    st.plotly_chart(fig, width="stretch", theme=None)
 
with st.sidebar:
    if (HERE / "owl.png").exists():
        st.image(str(HERE / "owl.png"), width=90)
    st.title("Zippto Night Owl")
    page = st.radio("Page", ["Executive overview", "City performance", "Unit economics", "Experiment",
                             "Customers", "Data quality", "Demand outlook", "12 questions"])
    st.subheader("Filters")
    cities = st.multiselect("City", sorted(data.city.unique()), placeholder="All cities")
    bands = st.multiselect("Hour band", sorted(data.band.unique()), placeholder="All hours")
    weeks = st.multiselect("Week", sorted(data.week.unique().tolist()), format_func=lambda w: f"W{w}",
                           placeholder="All weeks")
    groups = st.multiselect("Experiment group", sorted(data.grp.dropna().unique()), placeholder="Both")
    dates = st.date_input("Dates (IST)", (pd.Timestamp("2026-09-28"), data.date.max()),
                          min_value=data.date.min(), max_value=data.date.max())
 
df = data
if len(dates) == 2:
    df = df[df.date.between(pd.Timestamp(dates[0]), pd.Timestamp(dates[1]))]
for column, chosen in [("city", cities), ("band", bands), ("week", weeks), ("grp", groups)]:
    if chosen:
        df = df[df[column].isin(chosen)]
 
st.caption("NIGHT OWL / " + page.upper())
st.title(page)
fixed = page in ("Experiment", "Data quality", "Demand outlook", "12 questions")
if fixed:
    st.caption("This page uses the full analysis. Sidebar filters do not apply.")
elif df.empty:
    st.warning("No orders match these filters.")
    st.stop()
 
def summary(x, by):
    g = x.groupby(by)
    out = pd.DataFrame({"Orders": g.size(), "Net GMV": g.gmv.sum() - g.refund.sum(), "AOV": g.gmv.mean(),
                        "Margin per order": g.margin.mean(), "On-time %": 100 * g.on_time.mean(),
                        "Refund %": 100 * g.refund.sum() / g.gmv.sum()})
    repeat = x.groupby([by, "customer"]).size()
    out["Repeat %"] = 100 * (repeat >= 2).groupby(level=0).mean()
    return out
 
def table(frame):
    st.dataframe(frame.style.format({c: "{:,.0f}" if c in ("Orders", "Net GMV") else "{:,.2f}"
                                     for c in frame.columns}, na_rep="–"), width="stretch")
 
if page == "Executive overview":
    night, day = df[df.part == "night"], df[df.part == "day"]
    st.subheader("The answer in 10 seconds")
    st.caption("Verdicts from the full analysis since launch. They do not change with the filters.")
    verdicts = [("Do night orders make money?", "No", "Each one loses ₹21.52. A day order earns ₹97.17.", LOSS),
                ("Did free delivery pay off?", "No", "Extra night orders faded to zero by week 16.", LOSS),
                ("What should we do?", "Change it", "Stop free delivery. Trial Bengaluru and Mumbai; pause "
                 "Gurugram and Hyderabad.", DAY)]
    for col, (question, answer, why, colour) in zip(st.columns(3), verdicts):
        col.markdown(f'<div class="verdict" style="border-top-color:{colour}"><span>{question}</span>'
                     f'<div style="color:{colour}">{answer}</div><p>{why}</p></div>', unsafe_allow_html=True)
 
    st.subheader("Night against day")
    st.caption("These numbers follow your filters.")
    measures = [("Orders", lambda x: f"{len(x):,}"),
                ("Margin per order", lambda x: rupees(x.margin.mean(), 2)),
                ("Average order value", lambda x: rupees(x.gmv.mean(), 2)),
                ("Delivered on time", lambda x: f"{100 * x.on_time.mean():.2f}%"),
                ("Repeat customers", lambda x: f"{100 * (x.groupby('customer').size() >= 2).mean():.2f}%"),
                ("Refund rate", lambda x: f"{100 * x.refund.sum() / x.gmv.sum():.2f}%")]
    for start in (0, 3):
        for col, (name, value) in zip(st.columns(3), measures[start:start + 3]):
            n = value(night) if len(night) else "–"
            d = value(day) if len(day) else "–"
            col.markdown(f'<div class="card"><span>{name}</span><table class="vs"><tr>'
                         f'<td style="color:{NIGHT}">🌙 Night</td><td style="color:{DAY}">☀️ Day</td></tr>'
                         f'<tr><th>{n}</th><th>{d}</th></tr></table></div>', unsafe_allow_html=True)
    st.caption(f"All selected orders: {len(df):,} deliveries, {rupees(df.gmv.sum() - df.refund.sum())} net GMV, "
               f"{rupees(df.margin.sum())} total contribution.")
 
    left, right = st.columns(2)
    with left:
        city = df.groupby(["city", "Time"]).margin.mean().reset_index()
        fig = px.bar(city, x="city", y="margin", color="Time", barmode="group", color_discrete_map=COLORS,
                     text_auto=".1f", labels={"city": "", "margin": "₹ per order"})
        show(fig, title="Where is money lost? Margin per order")
        st.caption("Bars below zero are losses.")
    with right:
        weekly = df.groupby(["week", "Time"]).size().rename("Orders").reset_index()
        fig = px.line(weekly, x="week", y="Orders", color="Time", color_discrete_map=COLORS, markers=True,
                      labels={"week": "Week"})
        show(fig, title="Are night orders growing?")
        st.caption("Night delivery started in week 9.")
 
elif page == "City performance":
    city = df.groupby(["city", "Time"]).margin.mean().reset_index()
    show(px.bar(city, x="city", y="margin", color="Time", barmode="group", color_discrete_map=COLORS,
                text_auto=".2f"), 420, "Margin per order by city (₹)")
    table(summary(df, "city"))
    st.subheader("Drill down: city → store → hour band")
    chosen = st.selectbox("City", sorted(df.city.unique()))
    inside = df[df.city == chosen]
    table(summary(inside, "store_id"))
    store = st.selectbox("Store", sorted(inside.store_id.unique()))
    table(summary(inside[inside.store_id == store], "band"))
 
elif page == "Unit economics":
    part = st.radio("Show", sorted(df.Time.unique(), reverse=True), horizontal=True)
    x = df[df.Time == part]
    goods = 0.78 * (x.gmv - x.discount).sum()
    revenue = (0.22 * (x.gmv - x.discount) + x.fee).sum()
    packaging = 7 * len(x)
    stores = revenue - x.rider.sum() - packaging - x.margin.sum()
    n = len(x)
    steps = [x.gmv.sum(), -x.discount.sum(), -goods, x.fee.sum(), revenue, -x.rider.sum(), -packaging, -stores, x.margin.sum()]
    per = [v / n for v in steps]
    fig = go.Figure(go.Waterfall(
        x=["GMV", "Discount", "Goods cost", "Fee", "Revenue", "Riders", "Packaging", "Stores", "Margin"],
        y=per, measure=["absolute", "relative", "relative", "relative", "total", "relative", "relative", "relative", "total"],
        text=[rupees(v, 1) for v in per], textposition="outside",
        increasing_marker_color=DAY, decreasing_marker_color=LOSS, totals_marker_color=NIGHT))
    show(fig, 460, f"From GMV to margin, ₹ per order ({part.lower()})")
    st.subheader("Margin per order by city and hour band (₹)")
    table(df.pivot_table(index="city", columns="band", values="margin", aggfunc="mean"))
    st.caption("Night store cost is ₹2,300 per store-night, shared across that night's orders. "
               "Refunds are not deducted from margin.")
 
elif page == "Experiment":
    trial = data[(data.date >= "2026-09-28") & (data.part == "night")]
    per = {g: (trial.grp == g).sum() / n for g, n in USERS.items()}
    c = st.columns(3)
    card(c[0], "Control: night orders per user", f"{per['control']:.4f}")
    card(c[1], "Free delivery: night orders per user", f"{per['free_delivery']:.4f}")
    card(c[2], "Lift", f"{100 * (per['free_delivery'] / per['control'] - 1):.2f}%", "8-week average")
    w = trial.groupby(["week", "grp"]).size().unstack()
    lift = 100 * ((w.free_delivery / USERS["free_delivery"]) / (w.control / USERS["control"]) - 1)
    show(px.line(x=lift.index, y=lift.values, markers=True, labels={"x": "week", "y": "lift %"}),
         title="Lift by week: the effect fades")
    st.table(pd.DataFrame([
        ["Ordered at night", "+0.35 points", "−0.43 to 1.14", "0.38"],
        ["Night orders per user", "+0.097", "0.067 to 0.126", "<0.001"],
        ["Night order value (buyers)", "−₹0.42", "−6.43 to 5.59", "0.89"],
        ["Night margin per user, before store cost", "−₹12.49", "−14.16 to −10.81", "<0.001"],
        ["Total margin per user, before store cost", "−₹7.07", "−12.25 to −1.90", "0.007"]],
        columns=["Measure", "Adjusted effect", "95% CI", "p"]))
    st.caption("86.8% of the free group and 85.8% of control had ordered before launch (p = 0.002); "
               "effects adjust for pre-launch behaviour.")
 
elif page == "Customers":
    table(summary(df, "Time"))
    counts = df.groupby(["Time", "customer"]).size().clip(upper=10).rename("orders").reset_index()
    show(px.histogram(counts, x="orders", color="Time", barmode="group", color_discrete_map=COLORS),
         title="Orders per customer (10 means 10 or more)")
    st.write("Do night users order more by day? No clear change: difference −0.053 day orders per user "
             "(95% CI −0.114 to 0.008), compared with other users.")
 
elif page == "Data quality":
    st.table(pd.DataFrame([
        ["Duplicate orders", "3,702", "Kept one per order_id"],
        ["City spellings", "102,359", "Mapped to 4 cities"],
        ["UTC timestamps", "102,224", "Added 5 h 30 min"],
        ["Test orders", "900 after de-duplication", "Removed"],
        ["Refund rows", "10,005", "Joined to the original order"],
        ["Cancelled orders", "8,661", "Excluded"]], columns=["Issue", "Rows", "Fix"]))
    c = st.columns(3)
    card(c[0], "Raw rows", "340,249")
    card(c[1], "Clean rows", "335,647")
    card(c[2], "Delivered orders", "316,981")
 
elif page == "Demand outlook":
    daily = data[(data.date >= "2026-09-28") & (data.part == "night")].groupby("date").size()
    recent = daily[-28:]
    means = recent.groupby(recent.index.dayofweek).mean()
    future = pd.date_range(daily.index.max() + pd.Timedelta(days=1), periods=28)
    forecast = pd.Series(means.reindex(future.dayofweek).values, index=future)
    fig = go.Figure()
    fig.add_scatter(x=daily.index, y=daily.values, name="Actual", line_color=NIGHT)
    fig.add_scatter(x=forecast.index, y=forecast.values, name="Forecast", line=dict(color=DAY, dash="dash"))
    show(fig, 420, "Night orders per day, with a 4-week forecast")
    st.warning("Rough guide only: backtest error is 5.6%, worse than repeating last week (4.1%). "
               "It assumes free delivery continues.")
 
else:
    answers = {
        "Delivered orders after cleaning": "316,981",
        "Net GMV by city since launch": "Bengaluru ₹32,123,772; Mumbai ₹29,164,027; Gurugram ₹17,017,373; Hyderabad ₹16,815,853",
        "Night share of orders": "16.89%",
        "Average order value": "Night ₹475.08; day ₹575.30",
        "On-time": "Night 80.31%; day 66.58%",
        "Contribution margin per order": "Night −₹21.52; day ₹97.17",
        "City with the worst night margin": "Hyderabad, −₹52.14",
        "Night repeat rate": "85.72%",
        "Refund rate": "Night 2.72%; day 1.81%",
        "Duplicate rows removed": "3,702",
        "Raw rows in UTC": "102,224",
        "Night orders per assigned user": "Free 0.7467; control 0.6501; lift 14.85%"}
    question = st.selectbox("Pick a question", list(answers))
    st.markdown(f'<div class="card"><span>{question}</span><div>{answers[question]}</div></div>', unsafe_allow_html=True)
 
