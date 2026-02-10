
# ============================================================
# PROCUREMENT ANALYTICS DASHBOARD (STREAMLIT + SNOWFLAKE)
# GitHub Deploy Version (Streamlit Community Cloud)
# Database: PROCUREMENT_DB
# Schema: GOLD / SILVER
# ============================================================

import streamlit as st
import pandas as pd
import snowflake.connector

# ------------------------------------------------------------
# PAGE CONFIG
# ------------------------------------------------------------
st.set_page_config(page_title="Procurement Analytics Dashboard", layout="wide")

st.title("📦 Procurement Analytics Dashboard (Snowflake + Streamlit)")

# ------------------------------------------------------------
# SNOWFLAKE CONNECTION
# ------------------------------------------------------------
@st.cache_resource
def get_connection():
    conn = snowflake.connector.connect(
        user=st.secrets["snowflake"]["user"],
        password=st.secrets["snowflake"]["password"],
        account=st.secrets["snowflake"]["account"],
        warehouse=st.secrets["snowflake"]["warehouse"],
        database=st.secrets["snowflake"]["database"],
        schema=st.secrets["snowflake"]["schema"],
        role=st.secrets["snowflake"]["role"]
    )
    return conn


def load_data(query: str) -> pd.DataFrame:
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query)
    df = cur.fetch_pandas_all()
    cur.close()
    return df


# ------------------------------------------------------------
# HELPER FUNCTION FOR SQL LIST
# ------------------------------------------------------------
def sql_list(values):
    cleaned = []
    for v in values:
        v = str(v).replace("'", "''")   # escape single quote for SQL
        cleaned.append(f"'{v}'")
    return ",".join(cleaned)


# ============================================================
# FILTERS SIDEBAR
# ============================================================
st.sidebar.title("🔍 Filters")

# Get Year and Month from SILVER.PROCUREMENT_CLEAN
date_df = load_data("""
    SELECT DISTINCT YEAR(transaction_date) AS YEAR,
                    MONTH(transaction_date) AS MONTH
    FROM PROCUREMENT_DB.SILVER.PROCUREMENT_CLEAN
    ORDER BY YEAR, MONTH
""")

year_options = sorted(date_df["YEAR"].dropna().unique().tolist())
month_options = sorted(date_df["MONTH"].dropna().unique().tolist())

selected_years = st.sidebar.multiselect("Select Year", year_options, default=year_options)
selected_months = st.sidebar.multiselect("Select Month", month_options, default=month_options)

# Vendor filter
vendor_df = load_data("""
    SELECT DISTINCT vendor_name
    FROM PROCUREMENT_DB.SILVER.PROCUREMENT_CLEAN
    ORDER BY vendor_name
""")

vendor_options = vendor_df["VENDOR_NAME"].dropna().tolist()
selected_vendors = st.sidebar.multiselect("Select Vendor", vendor_options)

# City filter
city_df = load_data("""
    SELECT DISTINCT city
    FROM PROCUREMENT_DB.SILVER.PROCUREMENT_CLEAN
    ORDER BY city
""")

city_options = city_df["CITY"].dropna().tolist()
selected_cities = st.sidebar.multiselect("Select City", city_options)

# Category filter
cat_df = load_data("""
    SELECT DISTINCT category
    FROM PROCUREMENT_DB.SILVER.PROCUREMENT_CLEAN
    ORDER BY category
""")

category_options = cat_df["CATEGORY"].dropna().tolist()
selected_categories = st.sidebar.multiselect("Select Category", category_options)


# ============================================================
# BUILD WHERE CLAUSE
# ============================================================
conditions = []

if selected_years:
    year_list = ",".join(map(str, selected_years))
    conditions.append(f"YEAR(transaction_date) IN ({year_list})")

if selected_months:
    month_list = ",".join(map(str, selected_months))
    conditions.append(f"MONTH(transaction_date) IN ({month_list})")

if selected_vendors:
    vendor_list = sql_list(selected_vendors)
    conditions.append(f"vendor_name IN ({vendor_list})")

if selected_cities:
    city_list = sql_list(selected_cities)
    conditions.append(f"city IN ({city_list})")

if selected_categories:
    category_list = sql_list(selected_categories)
    conditions.append(f"category IN ({category_list})")

if conditions:
    where_clause = "WHERE " + " AND ".join(conditions)
else:
    where_clause = ""


# ============================================================
# FILTERED BASE DATA (SILVER CLEAN TABLE)
# ============================================================
filtered_df = load_data(f"""
    SELECT *
    FROM PROCUREMENT_DB.SILVER.PROCUREMENT_CLEAN
    {where_clause}
""")

# ============================================================
# KPI SECTION
# ============================================================
st.subheader("📊 Executive KPIs (Filtered)")

if filtered_df.empty:
    st.warning("⚠ No data found for the selected filters.")
else:
    total_spend = filtered_df["NET_AMOUNT"].sum()
    total_vendors = filtered_df["VENDOR_ID"].nunique()
    total_cities = filtered_df["CITY"].nunique()
    avg_discount = filtered_df["DISCOUNT_PCT"].mean()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("💰 Total Spend", f"{total_spend:,.2f}")
    col2.metric("🏢 Total Vendors", total_vendors)
    col3.metric("🌍 Total Cities", total_cities)
    col4.metric("📉 Avg Discount %", f"{avg_discount:.2f}")

st.markdown("---")


# ============================================================
# MONTHLY SPEND TREND
# ============================================================
st.subheader("📅 Monthly Spend Trend (Filtered)")

if not filtered_df.empty:
    monthly_trend = (
        filtered_df.groupby(["YEAR", "MONTH"])["NET_AMOUNT"]
        .sum()
        .reset_index()
        .sort_values(["YEAR", "MONTH"])
    )

    monthly_trend["YEAR_MONTH"] = monthly_trend["YEAR"].astype(str) + "-" + monthly_trend["MONTH"].astype(str)

    st.line_chart(monthly_trend.set_index("YEAR_MONTH")["NET_AMOUNT"])

st.markdown("---")


# ============================================================
# TOP VENDORS
# ============================================================
st.subheader("🏢 Top Vendor Spend (Filtered)")

if not filtered_df.empty:
    vendor_spend = (
        filtered_df.groupby("VENDOR_NAME")["NET_AMOUNT"]
        .sum()
        .reset_index()
        .sort_values("NET_AMOUNT", ascending=False)
        .head(15)
    )

    st.bar_chart(vendor_spend.set_index("VENDOR_NAME"))

st.markdown("---")


# ============================================================
# TOP CITIES
# ============================================================
st.subheader("🏙 Top City Spend (Filtered)")

if not filtered_df.empty:
    city_spend = (
        filtered_df.groupby("CITY")["NET_AMOUNT"]
        .sum()
        .reset_index()
        .sort_values("NET_AMOUNT", ascending=False)
        .head(15)
    )

    st.bar_chart(city_spend.set_index("CITY"))

st.markdown("---")


# ============================================================
# CATEGORY SPEND
# ============================================================
st.subheader("📦 Category Spend (Filtered)")

if not filtered_df.empty:
    category_spend = (
        filtered_df.groupby("CATEGORY")["NET_AMOUNT"]
        .sum()
        .reset_index()
        .sort_values("NET_AMOUNT", ascending=False)
    )

    st.bar_chart(category_spend.set_index("CATEGORY"))

st.markdown("---")


# ============================================================
# DISCOUNT EFFECTIVENESS
# ============================================================
st.subheader("🎯 Discount Effectiveness Analysis (Filtered)")

if not filtered_df.empty:
    discount_analysis = (
        filtered_df.groupby("VENDOR_NAME")
        .agg(
            AVG_DISCOUNT_PCT=("DISCOUNT_PCT", "mean"),
            TOTAL_DISCOUNT_VALUE=("DISCOUNT_AMOUNT", "sum")
        )
        .reset_index()
        .sort_values("TOTAL_DISCOUNT_VALUE", ascending=False)
        .head(20)
    )

    discount_analysis["AVG_DISCOUNT_PCT"] = discount_analysis["AVG_DISCOUNT_PCT"].round(2)
    discount_analysis["TOTAL_DISCOUNT_VALUE"] = discount_analysis["TOTAL_DISCOUNT_VALUE"].round(2)

    st.dataframe(discount_analysis, use_container_width=True)

st.markdown("---")


# ============================================================
# DETAILED RECORDS TABLE
# ============================================================
st.subheader("📌 Detailed Procurement Records (Filtered)")

if not filtered_df.empty:
    st.dataframe(filtered_df.head(200), use_container_width=True)

st.markdown("---")


# ============================================================
# FOOTER
# ============================================================
st.caption("✅ Built using Streamlit + Snowflake | Procurement Analytics Dashboard")
