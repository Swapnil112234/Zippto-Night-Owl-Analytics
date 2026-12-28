
from pathlib import Path

import pandas as pd
import streamlit as st

# --------------------------------------------------
# PAGE SETTINGS
# --------------------------------------------------

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide"
)

st.title("🦉 Zippto Night Owl Analytics")
st.caption(
    "Business question: Are late-night grocery deliveries profitable "
    "compared with daytime deliveries?"
)
st.markdown("---")


# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

@st.cache_data
def load_data():
    file_path = Path(__file__).parent / "orders_clean.parquet"

    if not file_path.exists():
        raise FileNotFoundError("orders_clean.parquet was not found.")

    df = pd.read_parquet(file_path)

    required_columns = [
        "city", "band", "week", "grp", "launched",
        "customer", "gmv", "refund", "margin",
        "on_time", "part"
    ]

    missing = [col for col in required_columns if col not in df.columns]

    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    return df


try:
    data = load_data()
except Exception as error:
    st.error(f"Unable to load the dataset: {error}")
    st.stop()


# --------------------------------------------------
# DATA PREPARATION
# --------------------------------------------------

data["part"] = data["part"].astype(str).str.strip().str.lower()
data["city"] = data["city"].astype(str)
data["band"] = data["band"].astype(str)

data["gmv"] = pd.to_numeric(data["gmv"], errors="coerce").fillna(0)
data["refund"] = pd.to_numeric(data["refund"], errors="coerce").fillna(0)
data["margin"] = pd.to_numeric(data["margin"], errors="coerce")
data["on_time"] = pd.to_numeric(data["on_time"], errors="coerce")

if "order_id" in data.columns:
    order_column = "order_id"
else:
    order_column = None


# --------------------------------------------------
# SIDEBAR FILTERS
# --------------------------------------------------

with st.sidebar:
    st.header("🔎 Dashboard Filters")

    period = st.radio(
        "Analysis Period",
        ["Since launch (28 Sep)", "All 16 weeks"]
    )

    city_options = sorted(data["city"].dropna().unique().tolist())
    selected_cities = st.multiselect(
        "Select City",
        city_options,
        default=city_options
    )

    band_options = sorted(data["band"].dropna().unique().tolist())
    selected_bands = st.multiselect(
        "Select Hour Band",
        band_options,
        default=band_options
    )

    week_options = sorted(data["week"].dropna().unique().tolist())
    selected_weeks = st.multiselect(
        "Select Week",
        week_options,
        default=week_options,
        format_func=lambda x: f"W{x}"
    )

    group_options = sorted(data["grp"].dropna().unique().tolist())
    selected_groups = st.multiselect(
        "Experiment Group",
        group_options,
        default=group_options
    )

    st.markdown("---")
    st.caption("Night period: 00:00–04:00 IST")


# --------------------------------------------------
# APPLY FILTERS
# --------------------------------------------------

df = data.copy()

if period.startswith("Since"):
    df = df[df["launched"] == True]

df = df[
    df["city"].isin(selected_cities)
    & df["band"].isin(selected_bands)
    & df["week"].isin(selected_weeks)
]

if selected_groups:
    df = df[df["grp"].isin(selected_groups)]

if df.empty:
    st.warning("No records match the selected filters.")
    st.stop()


# --------------------------------------------------
# METRIC CALCULATION
# --------------------------------------------------

def calculate_metrics(frame):

    if frame.empty:
        return {
            "Orders": 0,
            "Net GMV (₹)": 0,
            "AOV (₹)": 0,
            "Margin / Order (₹)": 0,
            "Repeat Rate (%)": 0,
            "On-time (%)": 0
        }

    orders = (
        frame[order_column].nunique()
        if order_column
        else len(frame)
    )

    customers = frame.groupby("customer").size()

    repeat_rate = (
        (customers >= 2).mean() * 100
        if len(customers) > 0 else 0
    )

    return {
        "Orders": orders,
        "Net GMV (₹)": frame["gmv"].sum() - frame["refund"].sum(),
        "AOV (₹)": frame["gmv"].mean(),
        "Margin / Order (₹)": frame["margin"].mean(),
        "Repeat Rate (%)": repeat_rate,
        "On-time (%)": frame["on_time"].mean() * 100
    }


# --------------------------------------------------
# KPI CARDS
# --------------------------------------------------

st.subheader("📊 Overall Business Performance")

overall = calculate_metrics(df)

kpi_columns = st.columns(6)

formats = {
    "Orders": "{:,.0f}",
    "Net GMV (₹)": "₹{:,.0f}",
    "AOV (₹)": "₹{:,.2f}",
    "Margin / Order (₹)": "₹{:,.2f}",
    "Repeat Rate (%)": "{:.2f}%",
    "On-time (%)": "{:.2f}%"
}

for column, (name, value) in zip(kpi_columns, overall.items()):
    column.metric(name, formats[name].format(value))


st.markdown("---")


# --------------------------------------------------
# NIGHT VS DAY COMPARISON
# --------------------------------------------------

st.subheader("🌙 Night vs ☀️ Day Performance")

night_df = df[df["part"] == "night"]
day_df = df[df["part"] == "day"]

comparison = pd.DataFrame({
    "Night": calculate_metrics(night_df),
    "Day": calculate_metrics(day_df)
}).T

st.dataframe(
    comparison.style.format({
        "Orders": "{:,.0f}",
        "Net GMV (₹)": "₹{:,.2f}",
        "AOV (₹)": "₹{:,.2f}",
        "Margin / Order (₹)": "₹{:,.2f}",
        "Repeat Rate (%)": "{:.2f}%",
        "On-time (%)": "{:.2f}%"
    }),
    use_container_width=True
)


# --------------------------------------------------
# BUSINESS VERDICT
# --------------------------------------------------

st.subheader("💡 Business Verdict")

night_margin = night_df["margin"].mean()
day_margin = day_df["margin"].mean()

if night_df.empty or day_df.empty:
    st.info(
        "Select filters that include both Night and Day records "
        "to compare their contribution margins."
    )

elif pd.isna(night_margin) or pd.isna(day_margin):
    st.warning("Margin information is unavailable for this comparison.")

else:
    difference = night_margin - day_margin

    col1, col2, col3 = st.columns(3)

    col1.metric("Night Margin / Order", f"₹{night_margin:,.2f}")
    col2.metric("Day Margin / Order", f"₹{day_margin:,.2f}")
    col3.metric(
        "Night vs Day Difference",
        f"₹{difference:,.2f}",
        delta=f"₹{difference:,.2f}"
    )

    if night_margin < 0:
        st.error(
            "Night deliveries are generating negative average "
            "contribution margin. The business should review "
            "night operating costs and pricing."
        )
    elif difference < 0:
        st.warning(
            "Night deliveries have positive average contribution margin, "
            "but perform worse than daytime deliveries. "
            "Pricing and operating costs should be reviewed."
        )
    else:
        st.success(
            "Night deliveries have a higher average contribution margin "
            "than daytime deliveries under the selected filters."
        )

st.caption(
    "Verdict is based on the existing margin column and the currently "
    "selected filters. It is not a causal experiment result."
)


st.markdown("---")


# --------------------------------------------------
# WEEKLY ORDER TREND
# --------------------------------------------------

st.subheader("📈 Weekly Order Trend")

if not df.empty:
    weekly = (
        df.groupby(["week", "part"])
        .size()
        .unstack(fill_value=0)
        .sort_index()
    )

    st.line_chart(weekly, use_container_width=True)


# --------------------------------------------------
# CITY-WISE MARGIN
# --------------------------------------------------

st.subheader("🏙️ City-wise Contribution Margin")

city_margin = (
    df.groupby(["city", "part"])["margin"]
    .mean()
    .unstack()
)

st.bar_chart(city_margin, use_container_width=True)


# --------------------------------------------------
# CITY-WISE DRILLDOWN
# --------------------------------------------------

st.markdown("---")
st.subheader("🔍 Detailed Business Drilldown")

city_table = (
    df.groupby("city")
    .apply(lambda x: pd.Series(calculate_metrics(x)))
    .reset_index()
)

st.markdown("**City Performance**")
st.dataframe(city_table, use_container_width=True, hide_index=True)


# --------------------------------------------------
# STORE DRILLDOWN
# --------------------------------------------------

if "store_id" in df.columns:

    selected_city = st.selectbox(
        "Choose a city",
        sorted(df["city"].unique())
    )

    city_data = df[df["city"] == selected_city]

    store_table = (
        city_data.groupby("store_id")
        .apply(lambda x: pd.Series(calculate_metrics(x)))
        .reset_index()
    )

    st.markdown(f"**Store Performance — {selected_city}**")
    st.dataframe(store_table, use_container_width=True, hide_index=True)


# --------------------------------------------------
# HOUR BAND DRILLDOWN
# --------------------------------------------------

st.markdown("**Performance by Hour Band**")

hour_table = (
    df.groupby("band")
    .apply(lambda x: pd.Series(calculate_metrics(x)))
    .reset_index()
)

st.dataframe(hour_table, use_container_width=True, hide_index=True)


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.markdown("---")

st.caption(
    "Zippto Night Owl Analytics | Data Analytics Project"
)

st.caption(
    "Technologies: Python, Pandas, Streamlit, Power BI and AI-assisted development."
)

st.caption(
    "AOV is calculated as the average GMV per row. "
    "Net GMV is calculated as total GMV minus total refunds. "
    "Margin per order uses the existing margin column."
)
