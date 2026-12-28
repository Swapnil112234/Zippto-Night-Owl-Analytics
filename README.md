
# 🌙 Zippto Night Owl Analytics

### Are late-night orders making or losing money?

An end-to-end data analytics project evaluating the financial and operational performance of Night Owl delivery for a 10-minute grocery delivery platform.

**Live Dashboard:** https://zippto-night-owl-analytics-opib24rlgjcgxdsqt8rvf2.streamlit.app/

**GitHub Repository:** https://github.com/Swapnil112234/Zippto-Night-Owl-Analytics

---

## 📌 Project Overview

Zippto is a quick-commerce grocery delivery platform operating across four cities.

This project analyzes more than 300K order records across 16 weeks to evaluate whether late-night delivery operations create sustainable business value.

The analysis focuses on comparing night and daytime performance, understanding unit economics, evaluating customer behavior, and measuring the impact of the Night Owl service launch.

- **Night delivery window:** 00:00–04:00 IST
- **Launch date:** 28 September 2026
- **Cities:** Bengaluru, Hyderabad, Mumbai and Gurugram

## 🎯 Business Objectives

- Evaluate night versus day order performance.
- Calculate Net GMV and Average Order Value.
- Analyze contribution margin and operating costs.
- Identify city-level profitability differences.
- Measure repeat customer behavior.
- Evaluate delivery reliability and refunds.
- Analyze experiment results and business impact.
- Provide recommendations for business decision-making.

## 🛠️ Technologies

- Python
- Pandas
- Streamlit
- Microsoft Power BI
- Power Query
- DAX
- Parquet
- Git and GitHub

## 📊 Live Dashboard

Explore the interactive dashboard:

**https://zippto-night-owl-analytics.streamlit.app/**

Dashboard features:

- Delivered orders
- Net GMV
- Average Order Value
- Margin per order
- Customer repeat rate
- On-time delivery percentage
- Night versus day comparison
- Weekly order trends
- City-wise margin analysis
- City, hour band, week and experiment filters
- Store-level drill-down

## 📁 Project Deliverables

| Module | Deliverable |
|---|---|
| M1 | [Data Quality Report](M1_Data_Quality.pdf) |
| M2 | [Unit Economics Analysis](M2_Unit_Economics.pdf) |
| M3 | [12 Business Questions and Answers](M3_12_Questions.pdf) |
| M4 | [Experiment Analysis](M4_Experiment.pdf) |
| M5 | [Dashboard Documentation](M5_Dashboard.pdf) |
| M6 | [CFO Memo](M6_CFO_Memo.pdf) |
| M7 | [AI Judgment](M7_AI_Judgment.pdf) |

Additional analysis:

- [12 Questions, Answers and Queries](Zippto_12_Questions_Answers_and_Queries.md)

## 🧹 Data Preparation

The project includes data preparation steps covering:

- Duplicate order identification and removal.
- Test order filtering.
- City name standardization.
- Timestamp validation and IST conversion.
- Order status handling.
- Refund treatment.
- Preparation of cleaned analytical data.

## 📂 Repository Structure

```text
Zippto-Night-Owl-Analytics/
│
├── README.md
├── app.py
├── requirements.txt
├── orders_clean.parquet
├── Zippto_Analysis.pbix
├── Zippto_12_Questions_Answers_and_Queries.md
│
├── M1_Data_Quality.pdf
├── M2_Unit_Economics.pdf
├── M3_12_Questions.pdf
├── M4_Experiment.pdf
├── M5_Dashboard.pdf
├── M6_CFO_Memo.pdf
└── M7_AI_Judgment.pdf
```

## 🚀 Run the Streamlit Dashboard Locally

Clone the repository:

```bash
git clone https://github.com/Swapnil112234/Zippto-Night-Owl-Analytics.git
```

Navigate into the project:

```bash
cd Zippto-Night-Owl-Analytics
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
streamlit run app.py
```

## 📈 Key Learning Outcomes

- Data cleaning and preparation.
- Exploratory data analysis.
- Business intelligence and dashboard development.
- Unit economics and contribution margin analysis.
- Experiment evaluation.
- KPI development and reporting.
- Communicating analytical findings to business stakeholders.

## 👨‍💻 Author

**Swapnil Sirsat**

Aspiring Data Analyst | Python | SQL | Power BI | Excel

- GitHub: https://github.com/Swapnil112234
- LinkedIn: https://www.linkedin.com/in/swapnil-sirsat-463614254/

---

*Zippto Night Owl Analytics — Turning operational data into business insights.*

