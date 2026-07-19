import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# =====================================================================
# STEP 2 --- PAGE CONFIG
# =====================================================================
st.set_page_config(
    page_title="NovaRetail Customer Intelligence Dashboard",
    page_icon="🛍️",
    layout="wide",
)

st.title("🛍️ NovaRetail Customer Intelligence Dashboard")
st.subheader("Revenue Growth, Customer Retention, and Segment Performance")
st.markdown(
    "This dashboard helps leadership explore customer behavior, revenue "
    "performance, growth opportunities, and potential decline indicators "
    "across NovaRetail's online and physical store channels. Use the "
    "filters in the sidebar to dynamically explore KPIs, charts, customer "
    "tables, and business insights."
)
st.divider()

# =====================================================================
# STEP 3 --- LOAD DATA
# =====================================================================

REQUIRED_LOGICAL_FIELDS = {
    "idx": "idx",
    "label": "label",
    "customerid": "CustomerID",
    "transactionid": "TransactionID",
    "transactiondate": "TransactionDate",
    "productcategory": "ProductCategory",
    "purchaseamount": "PurchaseAmount",
    "customeragegroup": "CustomerAgeGroup",
    "customergender": "CustomerGender",
    "customerregion": "CustomerRegion",
    "customersatisfaction": "CustomerSatisfaction",
    "retailchannel": "RetailChannel",
}


def normalize_col(col: str) -> str:
    return str(col).strip().lower().replace(" ", "_")


@st.cache_data
def load_data():
    df_raw = pd.read_excel("NR_dataset.xlsx", engine="openpyxl")

    # Normalize column names: strip whitespace, lowercase, replace spaces with underscores
    original_cols = list(df_raw.columns)
    normalized_cols = [normalize_col(c) for c in original_cols]
    df_raw.columns = normalized_cols

    # Build a lookup from normalized-no-underscore key to actual normalized column
    lookup = {c.replace("_", ""): c for c in normalized_cols}

    # Dynamically match required logical fields
    rename_map = {}
    missing_fields = []
    for key, display_name in REQUIRED_LOGICAL_FIELDS.items():
        match_key = key.replace("_", "")
        if match_key in lookup:
            rename_map[lookup[match_key]] = display_name
        else:
            missing_fields.append(display_name)

    if missing_fields:
        return None, missing_fields, df_raw

    df = df_raw.rename(columns=rename_map)

    # Keep only recognized logical columns (plus any extras, harmless to keep)
    # Convert date and numeric fields
    df["TransactionDate"] = pd.to_datetime(df["TransactionDate"], errors="coerce")
    df["PurchaseAmount"] = pd.to_numeric(df["PurchaseAmount"], errors="coerce")
    df["CustomerSatisfaction"] = pd.to_numeric(df["CustomerSatisfaction"], errors="coerce")

    # Remove fully duplicated rows
    df = df.drop_duplicates()

    # Exclude records missing critical transaction fields
    df = df.dropna(subset=["CustomerID", "TransactionID", "TransactionDate", "PurchaseAmount"])

    # Treat missing segment values as "Unclassified" rather than silently removing them
    df["label"] = df["label"].fillna("Unclassified")
    df["label"] = df["label"].astype(str).replace({"nan": "Unclassified", "None": "Unclassified"})

    return df, [], df_raw


try:
    df_clean, missing_fields, df_raw_debug = load_data()
except FileNotFoundError:
    st.error(
        "NR_dataset.xlsx could not be loaded. Confirm that the dataset "
        "is stored in the same GitHub repository as app.py."
    )
    st.stop()
except Exception as e:
    st.error(f"An unexpected error occurred while loading the dataset: {e}")
    st.stop()

if missing_fields:
    st.error(
        "The dataset is missing required logical fields: "
        + ", ".join(missing_fields)
    )
    st.write("Actual columns found in the dataset:")
    st.write(df_raw_debug.columns.tolist())
    st.stop()

if df_clean is None or df_clean.empty:
    st.error(
        "No valid records remain after data cleaning. Please check the "
        "dataset for missing CustomerID, TransactionID, TransactionDate, "
        "or PurchaseAmount values."
    )
    st.stop()

# Preserve the original cleaned dataframe (never modified further)
ORIGINAL_DF = df_clean.copy()

# =====================================================================
# HELPER FUNCTIONS
# =====================================================================

def safe_mode(series: pd.Series):
    """Safely identify the most frequent categorical value in a series."""
    s = series.dropna()
    if s.empty:
        return "Unknown"
    modes = s.mode()
    if modes.empty:
        return "Unknown"
    return modes.iloc[0]


def fmt_currency(value):
    try:
        if pd.isna(value):
            return "$0.00"
        return f"${value:,.2f}"
    except Exception:
        return "$0.00"


def fmt_pct(value):
    try:
        if pd.isna(value):
            return "0.00%"
        return f"{value:.2f}%"
    except Exception:
        return "0.00%"


# =====================================================================
# STEP 4 --- SIDEBAR FILTERS
# =====================================================================

st.sidebar.header("Dashboard Filters")

# Default values, derived dynamically from the dataset
min_date = ORIGINAL_DF["TransactionDate"].min().date()
max_date = ORIGINAL_DF["TransactionDate"].max().date()

all_segments = sorted(ORIGINAL_DF["label"].dropna().unique().tolist())
all_regions = sorted(ORIGINAL_DF["CustomerRegion"].dropna().unique().tolist())
all_categories = sorted(ORIGINAL_DF["ProductCategory"].dropna().unique().tolist())
all_channels = sorted(ORIGINAL_DF["RetailChannel"].dropna().unique().tolist())
all_age_groups = sorted(ORIGINAL_DF["CustomerAgeGroup"].dropna().unique().tolist())
all_genders = sorted(ORIGINAL_DF["CustomerGender"].dropna().unique().tolist())

# Initialize session state defaults
defaults = {
    "date_range": (min_date, max_date),
    "segment_filter": all_segments,
    "region_filter": all_regions,
    "category_filter": all_categories,
    "channel_filter": all_channels,
    "age_group_filter": all_age_groups,
    "gender_filter": all_genders,
    "top_n": 10,
}

for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val


def reset_filters():
    st.session_state["date_range"] = (min_date, max_date)
    st.session_state["segment_filter"] = all_segments
    st.session_state["region_filter"] = all_regions
    st.session_state["category_filter"] = all_categories
    st.session_state["channel_filter"] = all_channels
    st.session_state["age_group_filter"] = all_age_groups
    st.session_state["gender_filter"] = all_genders
    st.session_state["top_n"] = 10


date_range = st.sidebar.date_input(
    "Transaction Date Range",
    min_value=min_date,
    max_value=max_date,
    key="date_range",
)

segment_filter = st.sidebar.multiselect(
    "Customer Behavioral Segment",
    options=all_segments,
    key="segment_filter",
)

region_filter = st.sidebar.multiselect(
    "Customer Region",
    options=all_regions,
    key="region_filter",
)

category_filter = st.sidebar.multiselect(
    "Product Category",
    options=all_categories,
    key="category_filter",
)

channel_filter = st.sidebar.multiselect(
    "Retail Channel",
    options=all_channels,
    key="channel_filter",
)

age_group_filter = st.sidebar.multiselect(
    "Customer Age Group",
    options=all_age_groups,
    key="age_group_filter",
)

gender_filter = st.sidebar.multiselect(
    "Customer Gender",
    options=all_genders,
    key="gender_filter",
)

top_n = st.sidebar.radio(
    "Top Customers to Display",
    options=[5, 10, 20],
    key="top_n",
    horizontal=True,
)

st.sidebar.button(
    "🔄 Restore Default Filters",
    on_click=reset_filters,
    key="reset_sidebar",
)
# =====================================================================
# STEP 5 --- FILTERING LOGIC
# =====================================================================

filtered_df = ORIGINAL_DF.copy()

# Date range filter
if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
    filtered_df = filtered_df[
        (filtered_df["TransactionDate"] >= pd.to_datetime(start_date))
        & (filtered_df["TransactionDate"] <= pd.to_datetime(end_date))
    ]

if segment_filter:
    filtered_df = filtered_df[filtered_df["label"].isin(segment_filter)]
else:
    filtered_df = filtered_df.iloc[0:0]

if region_filter:
    filtered_df = filtered_df[filtered_df["CustomerRegion"].isin(region_filter)]
else:
    filtered_df = filtered_df.iloc[0:0]

if category_filter:
    filtered_df = filtered_df[filtered_df["ProductCategory"].isin(category_filter)]
else:
    filtered_df = filtered_df.iloc[0:0]

if channel_filter:
    filtered_df = filtered_df[filtered_df["RetailChannel"].isin(channel_filter)]
else:
    filtered_df = filtered_df.iloc[0:0]

if age_group_filter:
    filtered_df = filtered_df[filtered_df["CustomerAgeGroup"].isin(age_group_filter)]
else:
    filtered_df = filtered_df.iloc[0:0]

if gender_filter:
    filtered_df = filtered_df[filtered_df["CustomerGender"].isin(gender_filter)]
else:
    filtered_df = filtered_df.iloc[0:0]

if filtered_df.empty:
    st.warning("No records match the current filter selections. Adjust one or more filters.")
    # Restoring the filters happens in the on_click callback, which runs BEFORE the
    # script reruns -- so if the user clicks this button, the very next run will
    # already see the full default data and will never reach the st.stop() below.
    # st.stop() is therefore only ever reached when the user chooses not to reset.
    st.button("Reset All Filters", on_click=reset_filters, key="reset_empty_state")
    st.stop()

# =====================================================================
# STEP 6 --- KPI CARDS
# =====================================================================

st.header("Key Performance Indicators")

total_revenue = filtered_df["PurchaseAmount"].sum()
unique_customers = filtered_df["CustomerID"].nunique()
unique_transactions = filtered_df["TransactionID"].nunique()
avg_transaction_value = total_revenue / unique_transactions if unique_transactions > 0 else 0
avg_satisfaction = filtered_df["CustomerSatisfaction"].mean()

decline_revenue = filtered_df.loc[filtered_df["label"] == "Decline", "PurchaseAmount"].sum()
decline_share = (decline_revenue / total_revenue * 100) if total_revenue > 0 else 0

kpi_cols = st.columns(6)
kpi_cols[0].metric("Total Revenue", fmt_currency(total_revenue))
kpi_cols[1].metric("Unique Customers", f"{unique_customers:,}")
kpi_cols[2].metric("Unique Transactions", f"{unique_transactions:,}")
kpi_cols[3].metric("Avg. Transaction Value", fmt_currency(avg_transaction_value))
kpi_cols[4].metric(
    "Avg. Customer Satisfaction",
    f"{avg_satisfaction:.2f} / 5" if pd.notna(avg_satisfaction) else "N/A",
)
kpi_cols[5].metric("Decline Revenue Share", fmt_pct(decline_share))

st.divider()

# =====================================================================
# STEP 7 --- SEGMENT PERFORMANCE
# =====================================================================

st.header("Segment Performance")
seg_col1, seg_col2 = st.columns(2)

with seg_col1:
    seg_revenue = (
        filtered_df.groupby("label", as_index=False)["PurchaseAmount"]
        .sum()
        .rename(columns={"PurchaseAmount": "Revenue"})
        .sort_values("Revenue", ascending=False)
    )
    total_rev_for_pct = seg_revenue["Revenue"].sum()
    seg_revenue["PctOfRevenue"] = (
        seg_revenue["Revenue"] / total_rev_for_pct * 100 if total_rev_for_pct > 0 else 0
    )

    fig1 = px.bar(
        seg_revenue,
        x="label",
        y="Revenue",
        text="Revenue",
        title="Revenue by Customer Segment",
        labels={"label": "Segment", "Revenue": "Total Revenue ($)"},
        custom_data=["PctOfRevenue"],
    )
    fig1.update_traces(
        texttemplate="$%{y:,.0f}",
        textposition="outside",
        hovertemplate="Segment: %{x}<br>Revenue: $%{y:,.2f}<br>Share of Filtered Revenue: %{customdata[0]:.2f}%<extra></extra>",
    )
    fig1.update_layout(plot_bgcolor="white", paper_bgcolor="white", yaxis_tickprefix="$")
    st.plotly_chart(fig1, use_container_width=True)

with seg_col2:
    seg_customers = (
        filtered_df.groupby("label")["CustomerID"]
        .nunique()
        .reset_index()
        .rename(columns={"CustomerID": "UniqueCustomers"})
        .sort_values("UniqueCustomers", ascending=False)
    )
    fig2 = px.pie(
        seg_customers,
        names="label",
        values="UniqueCustomers",
        title="Unique Customers by Segment",
        hole=0.5,
    )
    fig2.update_traces(textinfo="label+percent", hovertemplate="Segment: %{label}<br>Customers: %{value}<extra></extra>")
    fig2.update_layout(paper_bgcolor="white")
    st.plotly_chart(fig2, use_container_width=True)

st.divider()

# =====================================================================
# STEP 8 --- REVENUE TRENDS
# =====================================================================

st.header("Revenue Trends")

trend_df = filtered_df.copy()
trend_df["MonthPeriod"] = trend_df["TransactionDate"].dt.to_period("M")
trend_df["Month"] = trend_df["MonthPeriod"].dt.to_timestamp()

monthly_revenue = (
    trend_df.groupby("Month", as_index=False)["PurchaseAmount"]
    .sum()
    .rename(columns={"PurchaseAmount": "Revenue"})
    .sort_values("Month")
)

fig3 = px.line(
    monthly_revenue,
    x="Month",
    y="Revenue",
    markers=True,
    title="Monthly Revenue Trend",
    labels={"Month": "Month", "Revenue": "Total Revenue ($)"},
)
fig3.update_traces(hovertemplate="Month: %{x|%b %Y}<br>Revenue: $%{y:,.2f}<extra></extra>")
fig3.update_layout(plot_bgcolor="white", paper_bgcolor="white", yaxis_tickprefix="$")
st.plotly_chart(fig3, use_container_width=True)

monthly_segment_revenue = (
    trend_df.groupby(["Month", "label"], as_index=False)["PurchaseAmount"]
    .sum()
    .rename(columns={"PurchaseAmount": "Revenue"})
    .sort_values("Month")
)

fig4 = px.line(
    monthly_segment_revenue,
    x="Month",
    y="Revenue",
    color="label",
    markers=True,
    title="Monthly Revenue Trend by Customer Segment",
    labels={"Month": "Month", "Revenue": "Total Revenue ($)", "label": "Segment"},
)
fig4.update_traces(hovertemplate="Month: %{x|%b %Y}<br>Revenue: $%{y:,.2f}<extra></extra>")
fig4.update_layout(plot_bgcolor="white", paper_bgcolor="white", yaxis_tickprefix="$")
st.plotly_chart(fig4, use_container_width=True)

st.divider()

# =====================================================================
# STEP 9 --- PRODUCT AND REGIONAL PERFORMANCE
# =====================================================================

st.header("Product and Regional Performance")

# Chart 5: Revenue by Product Category and Segment (top categories only)
category_totals = (
    filtered_df.groupby("ProductCategory")["PurchaseAmount"].sum().sort_values(ascending=False)
)
TOP_CATEGORY_LIMIT = 10
top_categories = category_totals.head(TOP_CATEGORY_LIMIT).index.tolist()

cat_seg_df = filtered_df[filtered_df["ProductCategory"].isin(top_categories)]
cat_seg_revenue = (
    cat_seg_df.groupby(["ProductCategory", "label"], as_index=False)["PurchaseAmount"]
    .sum()
    .rename(columns={"PurchaseAmount": "Revenue"})
)

fig5 = px.bar(
    cat_seg_revenue,
    x="ProductCategory",
    y="Revenue",
    color="label",
    barmode="group",
    title="Revenue by Product Category and Segment"
    + (f" (Top {TOP_CATEGORY_LIMIT} Categories by Revenue)" if len(category_totals) > TOP_CATEGORY_LIMIT else ""),
    labels={"ProductCategory": "Product Category", "Revenue": "Total Revenue ($)", "label": "Segment"},
)
fig5.update_layout(plot_bgcolor="white", paper_bgcolor="white", yaxis_tickprefix="$", xaxis_tickangle=-30)
st.plotly_chart(fig5, use_container_width=True)

# Chart 6: Revenue by Region
region_agg = filtered_df.groupby("CustomerRegion").agg(
    Revenue=("PurchaseAmount", "sum"),
    UniqueCustomers=("CustomerID", "nunique"),
    UniqueTransactions=("TransactionID", "nunique"),
).reset_index()
region_agg["AvgTransactionValue"] = region_agg["Revenue"] / region_agg["UniqueTransactions"].replace(0, np.nan)
region_agg = region_agg.sort_values("Revenue", ascending=True)  # ascending for horizontal bar top-down highest

fig6 = px.bar(
    region_agg,
    x="Revenue",
    y="CustomerRegion",
    orientation="h",
    title="Revenue by Region",
    labels={"Revenue": "Total Revenue ($)", "CustomerRegion": "Region"},
    custom_data=["UniqueCustomers", "UniqueTransactions", "AvgTransactionValue"],
)
fig6.update_traces(
    hovertemplate=(
        "Region: %{y}<br>Revenue: $%{x:,.2f}<br>Unique Customers: %{customdata[0]}<br>"
        "Unique Transactions: %{customdata[1]}<br>Avg Transaction Value: $%{customdata[2]:,.2f}<extra></extra>"
    )
)
fig6.update_layout(plot_bgcolor="white", paper_bgcolor="white", xaxis_tickprefix="$")
st.plotly_chart(fig6, use_container_width=True)

st.divider()

# =====================================================================
# STEP 10 --- RETAIL CHANNEL PERFORMANCE
# =====================================================================

st.header("Retail Channel Performance")

channel_agg = filtered_df.groupby("RetailChannel").agg(
    TotalRevenue=("PurchaseAmount", "sum"),
    UniqueCustomers=("CustomerID", "nunique"),
    UniqueTransactions=("TransactionID", "nunique"),
    AvgSatisfaction=("CustomerSatisfaction", "mean"),
).reset_index()
channel_agg["AvgTransactionValue"] = (
    channel_agg["TotalRevenue"] / channel_agg["UniqueTransactions"].replace(0, np.nan)
)

ch_col1, ch_col2 = st.columns([2, 1])

with ch_col1:
    fig7 = px.bar(
        channel_agg,
        x="RetailChannel",
        y="TotalRevenue",
        color="RetailChannel",
        title="Retail Channel Performance",
        labels={"RetailChannel": "Retail Channel", "TotalRevenue": "Total Revenue ($)"},
        custom_data=["UniqueCustomers", "UniqueTransactions", "AvgTransactionValue", "AvgSatisfaction"],
    )
    fig7.update_traces(
        hovertemplate=(
            "Channel: %{x}<br>Revenue: $%{y:,.2f}<br>Unique Customers: %{customdata[0]}<br>"
            "Unique Transactions: %{customdata[1]}<br>Avg Transaction Value: $%{customdata[2]:,.2f}<br>"
            "Avg Satisfaction: %{customdata[3]:.2f}<extra></extra>"
        )
    )
    fig7.update_layout(plot_bgcolor="white", paper_bgcolor="white", yaxis_tickprefix="$", showlegend=False)
    st.plotly_chart(fig7, use_container_width=True)

with ch_col2:
    display_channel = channel_agg.copy()
    display_channel["TotalRevenue"] = display_channel["TotalRevenue"].apply(fmt_currency)
    display_channel["AvgTransactionValue"] = display_channel["AvgTransactionValue"].apply(fmt_currency)
    display_channel["AvgSatisfaction"] = display_channel["AvgSatisfaction"].round(2)
    st.dataframe(display_channel, use_container_width=True, hide_index=True)

st.divider()

# =====================================================================
# STEP 11 --- SATISFACTION ANALYSIS
# =====================================================================

st.header("Customer Satisfaction by Segment")

satisfaction_data = filtered_df.dropna(subset=["CustomerSatisfaction"])

if satisfaction_data.empty:
    st.info("No satisfaction data is available for the current filter selections.")
else:
    obs_per_segment = satisfaction_data.groupby("label")["CustomerSatisfaction"].count()
    use_boxplot = (obs_per_segment >= 5).all() and len(obs_per_segment) > 0

    if use_boxplot:
        fig8 = px.box(
            satisfaction_data,
            x="label",
            y="CustomerSatisfaction",
            color="label",
            title="Customer Satisfaction by Segment",
            labels={"label": "Segment", "CustomerSatisfaction": "Satisfaction (1-5)"},
            points="all",
        )
    else:
        avg_sat_by_segment = (
            satisfaction_data.groupby("label", as_index=False)["CustomerSatisfaction"]
            .mean()
            .rename(columns={"CustomerSatisfaction": "AvgSatisfaction"})
        )
        fig8 = px.bar(
            avg_sat_by_segment,
            x="label",
            y="AvgSatisfaction",
            color="label",
            title="Customer Satisfaction by Segment (Average, Limited Observations)",
            labels={"label": "Segment", "AvgSatisfaction": "Average Satisfaction (1-5)"},
        )
    fig8.update_layout(plot_bgcolor="white", paper_bgcolor="white", showlegend=False)
    st.plotly_chart(fig8, use_container_width=True)

st.divider()

# =====================================================================
# STEP 12 --- CUSTOMER-LEVEL AGGREGATION
# =====================================================================

reference_date = filtered_df["TransactionDate"].max()

customer_agg = filtered_df.groupby("CustomerID").apply(
    lambda g: pd.Series({
        "Segment": safe_mode(g["label"]),
        "TotalRevenue": g["PurchaseAmount"].sum(),
        "TransactionCount": g["TransactionID"].nunique(),
        "AvgSatisfaction": g["CustomerSatisfaction"].mean(),
        "MostRecentTransaction": g["TransactionDate"].max(),
        "NumProductCategories": g["ProductCategory"].nunique(),
        "PrimaryProductCategory": safe_mode(g["ProductCategory"]),
        "PrimaryRetailChannel": safe_mode(g["RetailChannel"]),
        "PrimaryRegion": safe_mode(g["CustomerRegion"]),
    }),
    include_groups=False,
).reset_index()

customer_agg["AvgTransactionValue"] = (
    customer_agg["TotalRevenue"] / customer_agg["TransactionCount"].replace(0, np.nan)
)
customer_agg["DaysSinceLastTransaction"] = (
    reference_date - customer_agg["MostRecentTransaction"]
).dt.days

st.divider()

# =====================================================================
# STEP 13 --- TOP REVENUE CUSTOMERS
# =====================================================================

st.header("Top Revenue-Generating Customers")
st.caption(f"Showing Top {top_n} customers by total revenue (adjust in the sidebar).")

top_customers = customer_agg.sort_values("TotalRevenue", ascending=False).head(top_n).copy()

top_customers_display = top_customers[[
    "CustomerID", "Segment", "TotalRevenue", "TransactionCount", "AvgTransactionValue",
    "AvgSatisfaction", "PrimaryProductCategory", "PrimaryRetailChannel", "MostRecentTransaction",
]].rename(columns={
    "TransactionCount": "Number of Transactions",
    "AvgTransactionValue": "Avg. Transaction Value",
    "AvgSatisfaction": "Avg. Satisfaction",
    "PrimaryProductCategory": "Primary Product Category",
    "PrimaryRetailChannel": "Primary Retail Channel",
    "MostRecentTransaction": "Most Recent Transaction",
    "TotalRevenue": "Total Revenue",
})

top_customers_display["Total Revenue"] = top_customers_display["Total Revenue"].apply(fmt_currency)
top_customers_display["Avg. Transaction Value"] = top_customers_display["Avg. Transaction Value"].apply(fmt_currency)
top_customers_display["Avg. Satisfaction"] = top_customers_display["Avg. Satisfaction"].round(2)
top_customers_display["Most Recent Transaction"] = top_customers_display["Most Recent Transaction"].dt.strftime("%Y-%m-%d")

st.dataframe(top_customers_display, use_container_width=True, hide_index=True)

st.divider()

# =====================================================================
# STEP 14 --- CUSTOMERS AT RISK
# =====================================================================

st.header("Customers at Risk")
st.caption(
    "This is a descriptive risk indicator based on relative percentile ranking within "
    "the Decline segment. It is NOT a churn probability, a prediction, or evidence of "
    "causation — it simply highlights customers with comparatively lower engagement."
)

decline_customers = customer_agg[customer_agg["Segment"] == "Decline"].copy()

if decline_customers.empty:
    st.info("No Decline-segment customers remain in the current filter selection.")
else:
    # Lower satisfaction, lower frequency, lower revenue, more days since last transaction -> higher risk
    decline_customers["Pct_LowSatisfaction"] = 1 - decline_customers["AvgSatisfaction"].rank(pct=True, na_option="bottom")
    decline_customers["Pct_LowFrequency"] = 1 - decline_customers["TransactionCount"].rank(pct=True)
    decline_customers["Pct_LowRevenue"] = 1 - decline_customers["TotalRevenue"].rank(pct=True)
    decline_customers["Pct_HighRecency"] = decline_customers["DaysSinceLastTransaction"].rank(pct=True)

    decline_customers["RiskScore"] = (
        decline_customers[["Pct_LowSatisfaction", "Pct_LowFrequency", "Pct_LowRevenue", "Pct_HighRecency"]]
        .mean(axis=1) * 100
    )

    decline_display = decline_customers.sort_values("RiskScore", ascending=False)[[
        "CustomerID", "PrimaryRegion", "TotalRevenue", "TransactionCount",
        "AvgSatisfaction", "DaysSinceLastTransaction", "RiskScore",
    ]].rename(columns={
        "PrimaryRegion": "Region",
        "TotalRevenue": "Total Revenue",
        "TransactionCount": "Number of Transactions",
        "AvgSatisfaction": "Avg. Satisfaction",
        "DaysSinceLastTransaction": "Days Since Most Recent Transaction",
        "RiskScore": "Descriptive Risk Percentile Score",
    })

    decline_display["Total Revenue"] = decline_display["Total Revenue"].apply(fmt_currency)
    decline_display["Avg. Satisfaction"] = decline_display["Avg. Satisfaction"].round(2)
    decline_display["Descriptive Risk Percentile Score"] = decline_display["Descriptive Risk Percentile Score"].round(1)

    st.dataframe(decline_display, use_container_width=True, hide_index=True)

st.divider()

# =====================================================================
# STEP 15 --- GROWTH OPPORTUNITIES
# =====================================================================

st.header("Growth Opportunities")
st.caption(
    "This ranking is descriptive, not predictive. It highlights Promising and Growth "
    "customers with comparatively higher revenue, satisfaction, transaction frequency, "
    "and category breadth — it does not forecast future behavior."
)

growth_customers = customer_agg[customer_agg["Segment"].isin(["Promising", "Growth"])].copy()

if growth_customers.empty:
    st.info("No Promising or Growth customers remain in the current filter selection.")
else:
    growth_customers["Pct_Revenue"] = growth_customers["TotalRevenue"].rank(pct=True)
    growth_customers["Pct_Satisfaction"] = growth_customers["AvgSatisfaction"].rank(pct=True, na_option="bottom")
    growth_customers["Pct_Transactions"] = growth_customers["TransactionCount"].rank(pct=True)
    growth_customers["Pct_Categories"] = growth_customers["NumProductCategories"].rank(pct=True)

    growth_customers["OpportunityScore"] = (
        growth_customers[["Pct_Revenue", "Pct_Satisfaction", "Pct_Transactions", "Pct_Categories"]]
        .mean(axis=1) * 100
    )

    growth_display = growth_customers.sort_values("OpportunityScore", ascending=False)[[
        "CustomerID", "Segment", "PrimaryRegion", "TotalRevenue", "TransactionCount",
        "NumProductCategories", "AvgSatisfaction", "OpportunityScore",
    ]].rename(columns={
        "PrimaryRegion": "Region",
        "TotalRevenue": "Total Revenue",
        "TransactionCount": "Transactions",
        "NumProductCategories": "Number of Product Categories Purchased",
        "AvgSatisfaction": "Avg. Satisfaction",
        "OpportunityScore": "Descriptive Opportunity Percentile Score",
    })

    growth_display["Total Revenue"] = growth_display["Total Revenue"].apply(fmt_currency)
    growth_display["Avg. Satisfaction"] = growth_display["Avg. Satisfaction"].round(2)
    growth_display["Descriptive Opportunity Percentile Score"] = growth_display["Descriptive Opportunity Percentile Score"].round(1)

    st.dataframe(growth_display, use_container_width=True, hide_index=True)

st.divider()

# =====================================================================
# STEP 16 --- DYNAMIC BUSINESS INSIGHTS
# =====================================================================

st.header("Dynamic Business Insights")

insights = []

# Insight 1: highest-revenue segment
if not seg_revenue.empty:
    top_segment_row = seg_revenue.iloc[0]
    insights.append(
        f"**Top Segment:** The **{top_segment_row['label']}** segment generates the most "
        f"revenue among the current selection, contributing {fmt_currency(top_segment_row['Revenue'])} "
        f"({top_segment_row['PctOfRevenue']:.1f}% of filtered revenue)."
    )

# Insight 2: highest-revenue region and category
top_region_row = region_agg.sort_values("Revenue", ascending=False).iloc[0] if not region_agg.empty else None
top_category_val = category_totals.index[0] if len(category_totals) > 0 else None
if top_region_row is not None and top_category_val is not None:
    insights.append(
        f"**Top Region & Category:** The **{top_region_row['CustomerRegion']}** region and the "
        f"**{top_category_val}** product category are the strongest revenue contributors "
        f"in the current selection, generating {fmt_currency(top_region_row['Revenue'])} and "
        f"{fmt_currency(category_totals.iloc[0])} respectively."
    )

# Insight 3: recommended priority
priority_parts = []
if decline_share > 20:
    priority_parts.append(f"the Decline segment accounts for {decline_share:.1f}% of revenue")
if pd.notna(avg_satisfaction) and avg_satisfaction < 3.5:
    priority_parts.append(f"average satisfaction is relatively low at {avg_satisfaction:.2f}/5")

best_channel_row = channel_agg.sort_values("TotalRevenue", ascending=False).iloc[0] if not channel_agg.empty else None
if best_channel_row is not None:
    priority_parts.append(f"{best_channel_row['RetailChannel']} is the leading retail channel by revenue")

growth_count = len(growth_customers) if not growth_customers.empty else 0
if growth_count > 0:
    priority_parts.append(f"{growth_count} Promising/Growth customers represent expansion potential")

if priority_parts:
    priority_text = "; ".join(priority_parts)
    insights.append(
        f"**Recommended Priority:** Based on current filtered data ({priority_text}), "
        "leadership may want to balance retention efforts on the Decline segment with "
        "continued investment in growth-oriented customers and the top-performing "
        "retail channel. This observation is descriptive and does not imply causation."
    )
else:
    insights.append(
        "**Recommended Priority:** Current filtered data shows no strong warning signals; "
        "continue monitoring segment performance, satisfaction, and channel trends regularly. "
        "This observation is descriptive and does not imply causation."
    )

for i, insight in enumerate(insights[:3], start=1):
    st.markdown(f"{i}. {insight}")

st.divider()

# =====================================================================
# STEP 17 --- FILTERED TRANSACTION DATA
# =====================================================================

st.header("Filtered Transaction Data")
with st.expander("View filtered transaction-level records", expanded=False):
    st.dataframe(
        filtered_df,
        use_container_width=True,
        hide_index=True,
    )

# =====================================================================
# STEP 18 --- DOWNLOAD BUTTON
# =====================================================================

csv_data = filtered_df.to_csv(index=False).encode("utf-8")
st.download_button(
    label="Download Filtered Data as CSV",
    data=csv_data,
    file_name="NovaRetail_filtered_data.csv",
    mime="text/csv",
)

st.caption("NovaRetail Customer Intelligence Dashboard — data reflects current sidebar filter selections.")