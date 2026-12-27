
import pandas as pd
import numpy as np
from scipy import stats

print("=" * 60)
print("ZIPTO NIGHT OWL - BUSINESS ANALYSIS")
print("=" * 60)

# --------------------------------------------------
# 1. LOAD DATA
# --------------------------------------------------

base = "1797833337810-zippto_night_owl_v1.1/"

orders = pd.read_csv("cleaned_orders.csv")
refunds = pd.read_csv("cleaned_refunds.csv")
assignments = pd.read_csv(base + "experiment_assignment.csv")
stores = pd.read_csv(base + "stores.csv")
rider_costs = pd.read_csv(base + "cost_rider_by_hour.csv")
raw = pd.read_csv(base + "orders.csv")

GROSS_MARGIN = 0.22
PACKAGING_COST = 7.0
NIGHT_STORE_COST = 2300.0
LAUNCH_DATE = pd.Timestamp("2026-09-28").date()

# --------------------------------------------------
# 2. CONVERT CLEANED ORDER TIMESTAMPS TO IST
# --------------------------------------------------

orders["time_ist"] = pd.to_datetime(
    orders["created_at_ist"],
    utc=True
).dt.tz_convert("Asia/Kolkata")

orders["date"] = orders["time_ist"].dt.date
orders["hour"] = orders["time_ist"].dt.hour

orders["period"] = np.where(
    orders["hour"].between(0, 3),
    "Night",
    "Day"
)

# --------------------------------------------------
# 3. LINK REFUNDS TO ORIGINAL ORDERS
# --------------------------------------------------

refund_summary = (
    refunds.groupby("original_order_id")["gmv"]
    .sum()
    .rename("refund_gmv")
)

orders = orders.merge(
    refund_summary,
    left_on="order_id",
    right_index=True,
    how="left"
)

orders["refund_gmv"] = orders["refund_gmv"].fillna(0)

orders["net_gmv"] = (
    orders["gmv"] + orders["refund_gmv"]
)

# --------------------------------------------------
# 4. RAW DATA QUALITY COUNTS
# --------------------------------------------------

exact_duplicates = raw.duplicated().sum()

duplicate_rows = raw.duplicated(
    subset="order_id"
).sum()

utc_rows = raw["created_at"].str.endswith(
    "Z", na=False
).sum()

print("\nDATA QUALITY COUNTS")
print("Raw rows:", len(raw))
print("Exact duplicate rows:", exact_duplicates)
print("Duplicate order ID rows removed:", duplicate_rows)
print("Raw UTC timestamp rows:", utc_rows)

# --------------------------------------------------
# 5. PREPARE ALL STORE-NIGHTS
# --------------------------------------------------

raw["source_priority"] = raw["source_system"].map({
    "app": 0,
    "legacy_pos": 1
}).fillna(2)

raw_unique = raw.sort_values(
    "source_priority"
).drop_duplicates(
    subset="order_id",
    keep="first"
).copy()

raw_unique = raw_unique[
    raw_unique["is_test"] == False
].copy()

app_mask = (
    raw_unique["source_system"].str.lower() == "app"
)

legacy_mask = (
    raw_unique["source_system"].str.lower() == "legacy_pos"
)

# Store timestamps temporarily as strings
# to avoid timezone dtype conflicts.

raw_unique["time_ist"] = pd.Series(
    index=raw_unique.index,
    dtype="object"
)

app_times = pd.to_datetime(
    raw_unique.loc[app_mask, "created_at"],
    errors="coerce"
).dt.tz_localize("Asia/Kolkata")

legacy_times = pd.to_datetime(
    raw_unique.loc[legacy_mask, "created_at"],
    errors="coerce",
    utc=True
).dt.tz_convert("Asia/Kolkata")

raw_unique.loc[app_mask, "time_ist"] = (
    app_times.astype(str)
)

raw_unique.loc[legacy_mask, "time_ist"] = (
    legacy_times.astype(str)
)

raw_unique["time_ist"] = pd.to_datetime(
    raw_unique["time_ist"],
    utc=True
).dt.tz_convert("Asia/Kolkata")

# last night = last delivered order date (refund rows are dated later)
raw_end_date = orders["date"].max()

all_nights = pd.date_range(
    start=str(LAUNCH_DATE),
    end=str(raw_end_date),
    freq="D"
)

night_enabled = stores[
    stores["night_enabled"] == True
].copy()

total_store_nights = (
    len(night_enabled) * len(all_nights)
)

total_night_store_cost = (
    total_store_nights * NIGHT_STORE_COST
)

print("\nSTORE-NIGHT COST")
print("Night-enabled stores:", len(night_enabled))
print("Calendar nights since launch:", len(all_nights))
print("Total store-nights:", total_store_nights)
print("Total night store cost: Rs.", total_night_store_cost)

# --------------------------------------------------
# 6. CALCULATE RIDER COST AND REVENUE
# --------------------------------------------------

orders = orders.merge(
    rider_costs,
    on="hour",
    how="left",
    validate="many_to_one"
)

orders["net_revenue"] = (
    GROSS_MARGIN
    * (
        orders["gmv"]
        - orders["discount"]
    )
    + orders["delivery_fee"]
)

orders["variable_cost"] = (
    orders["rider_cost_per_order"]
    + PACKAGING_COST
)

orders["margin_before_store_cost"] = (
    orders["net_revenue"]
    - orders["variable_cost"]
)

# --------------------------------------------------
# 7. ALLOCATE NIGHT STORE COST
# --------------------------------------------------

night_orders = orders[
    (orders["date"] >= LAUNCH_DATE)
    & (orders["period"] == "Night")
].copy()

night_orders = night_orders.merge(
    night_enabled[["store_id"]],
    on="store_id",
    how="left",
    indicator=True
)

night_orders["eligible_store"] = (
    night_orders["_merge"] == "both"
)

eligible_orders = night_orders[
    night_orders["eligible_store"]
].copy()

store_night_counts = (
    eligible_orders.groupby(
        ["store_id", "date"]
    )["order_id"].transform("count")
)

eligible_orders["store_cost_per_order"] = (
    NIGHT_STORE_COST / store_night_counts
)

store_cost_map = eligible_orders.set_index(
    "order_id"
)["store_cost_per_order"]

orders["store_cost_per_order"] = (
    orders["order_id"].map(store_cost_map).fillna(0)
)

orders["contribution_margin"] = (
    orders["margin_before_store_cost"]
    - orders["store_cost_per_order"]
)

# --------------------------------------------------
# 8. SINCE LAUNCH DATA
# --------------------------------------------------

since_launch = orders[
    orders["date"] >= LAUNCH_DATE
].copy()

night = since_launch[
    since_launch["period"] == "Night"
].copy()

day = since_launch[
    since_launch["period"] == "Day"
].copy()

print("\nSINCE LAUNCH")
print("Delivered orders:", len(since_launch))
print("Night orders:", len(night))
print("Day orders:", len(day))

# --------------------------------------------------
# QUESTION 1 - DELIVERED ORDERS
# --------------------------------------------------

q1 = len(orders)

# --------------------------------------------------
# QUESTION 2 - NET GMV BY CITY
# --------------------------------------------------

q2 = (
    since_launch.groupby("city")["net_gmv"]
    .sum()
    .sort_values(ascending=False)
    .reset_index()
)

q2.to_csv("city_net_gmv.csv", index=False)

# --------------------------------------------------
# QUESTION 3 - NIGHT ORDER SHARE
# --------------------------------------------------

q3 = (
    len(night) / len(since_launch) * 100
)

# --------------------------------------------------
# QUESTION 4 - AOV NIGHT VS DAY
# --------------------------------------------------

q4 = since_launch.groupby("period")["gmv"].mean()

# --------------------------------------------------
# QUESTION 5 - ON-TIME DELIVERY
# --------------------------------------------------

valid_delivery = since_launch[
    since_launch["delivered_minutes"].notna()
].copy()

valid_delivery["on_time"] = (
    valid_delivery["delivered_minutes"]
    <= valid_delivery["promised_minutes"]
)

q5 = (
    valid_delivery.groupby("period")["on_time"].mean() * 100
)

print("\nOn-time calculation eligible orders:", len(valid_delivery))
print("Orders missing delivered minutes:",
      since_launch["delivered_minutes"].isna().sum())

# --------------------------------------------------
# QUESTION 6 - CONTRIBUTION MARGIN PER ORDER
# --------------------------------------------------

night_margin_total = (
    night["margin_before_store_cost"].sum()
    - total_night_store_cost
)

night_margin_per_order = (
    night_margin_total / len(night)
)

day_margin_per_order = (
    day["contribution_margin"].sum() / len(day)
)

# --------------------------------------------------
# QUESTION 7 - CITY WITH LOWEST NIGHT MARGIN
# --------------------------------------------------

city_night_summary = (
    night.groupby("city")
    .agg(
        orders=("order_id", "count"),
        margin_before_store_cost=(
            "margin_before_store_cost", "sum"
        )
    )
    .reset_index()
)

enabled_by_city = (
    night_enabled.groupby("city")["store_id"].nunique()
)

city_night_summary["enabled_stores"] = (
    city_night_summary["city"]
    .map(enabled_by_city)
    .fillna(0)
)

city_night_summary["store_cost"] = (
    city_night_summary["enabled_stores"]
    * len(all_nights)
    * NIGHT_STORE_COST
)

city_night_summary["margin_per_order"] = (
    city_night_summary["margin_before_store_cost"]
    - city_night_summary["store_cost"]
) / city_night_summary["orders"]

city_night_summary = city_night_summary.sort_values(
    "margin_per_order"
)

city_night_summary.to_csv(
    "city_night_margin.csv",
    index=False
)

# --------------------------------------------------
# QUESTION 8 - NIGHT REPEAT RATE
# --------------------------------------------------

customer_night_orders = (
    night.groupby("customer_id")["order_id"].count()
)

customers_with_night = len(customer_night_orders)

repeat_customers = (
    customer_night_orders >= 2
).sum()

q8 = (
    repeat_customers / customers_with_night * 100
)

# --------------------------------------------------
# QUESTION 9 - REFUND RATE
# --------------------------------------------------

refund_rates = (
    since_launch.groupby("period")
    .agg(
        gross_gmv=("gmv", "sum"),
        refund_gmv=("refund_gmv", "sum")
    )
)

refund_rates["refund_rate_percent"] = (
    -refund_rates["refund_gmv"]
    / refund_rates["gross_gmv"]
    * 100
)

refund_rates.to_csv("refund_rate_summary.csv")

# --------------------------------------------------
# QUESTION 10 AND 11 - DATA QUALITY
# --------------------------------------------------

q10 = int(duplicate_rows)
q11 = int(utc_rows)

# --------------------------------------------------
# QUESTION 12 - EXPERIMENT ANALYSIS
# --------------------------------------------------

experiment_orders = night.merge(
    assignments[["customer_id", "experiment_group"]],
    on="customer_id",
    how="inner"
)

user_orders = (
    experiment_orders.groupby(
        ["customer_id", "experiment_group"]
    )
    .agg(
        night_orders=("order_id", "count"),
        average_gmv=("gmv", "mean"),
        average_margin=("margin_before_store_cost", "mean")
    )
    .reset_index()
)

user_data = assignments.merge(
    user_orders,
    on=["customer_id", "experiment_group"],
    how="left"
)

user_data["night_orders"] = (
    user_data["night_orders"].fillna(0)
)

user_data["night_buyer"] = (
    user_data["night_orders"] > 0
)

experiment_summary = (
    user_data.groupby("experiment_group")
    .agg(
        assigned_users=("customer_id", "count"),
        night_orders=("night_orders", "sum"),
        night_buyers=("night_buyer", "sum"),
        orders_per_user=("night_orders", "mean")
    )
)

experiment_summary["conversion_percent"] = (
    experiment_summary["night_buyers"]
    / experiment_summary["assigned_users"] * 100
)

experiment_summary["orders_per_buyer"] = (
    experiment_summary["night_orders"]
    / experiment_summary["night_buyers"]
)

experiment_summary.to_csv("experiment_summary.csv")

# User-level statistical test
free = user_data.loc[
    user_data["experiment_group"] == "free_delivery",
    "night_orders"
].to_numpy()

control = user_data.loc[
    user_data["experiment_group"] == "control",
    "night_orders"
].to_numpy()

test_result = stats.ttest_ind(
    free,
    control,
    equal_var=False
)

difference = free.mean() - control.mean()

se = np.sqrt(
    free.var(ddof=1) / len(free)
    + control.var(ddof=1) / len(control)
)

df = (
    (
        free.var(ddof=1) / len(free)
        + control.var(ddof=1) / len(control)
    ) ** 2
    /
    (
        (free.var(ddof=1) / len(free)) ** 2 / (len(free) - 1)
        +
        (control.var(ddof=1) / len(control)) ** 2 / (len(control) - 1)
    )
)

critical = stats.t.ppf(0.975, df)

ci_low = difference - critical * se
ci_high = difference + critical * se

lift = (
    difference / control.mean() * 100
)

# --------------------------------------------------
# EXPERIMENT AOV AND MARGIN COMPARISON
# --------------------------------------------------

experiment_order_summary = (
    experiment_orders.groupby("experiment_group")
    .agg(
        average_order_value=("gmv", "mean"),
        average_variable_margin=("margin_before_store_cost", "mean")
    )
)

# --------------------------------------------------
# WEEKLY NOVELTY EFFECT
# --------------------------------------------------

weekly = experiment_orders.copy()

weekly["week"] = (
    weekly["time_ist"]
    .dt.tz_localize(None)
    .dt.to_period("W")
    .astype(str)
)

weekly_counts = (
    weekly.groupby(["week", "experiment_group"])
    .agg(night_orders=("order_id", "count"))
    .reset_index()
)

weekly_users = (
    assignments.groupby("experiment_group")["customer_id"].count()
)

weekly_counts["assigned_users"] = (
    weekly_counts["experiment_group"].map(weekly_users)
)

weekly_counts["orders_per_user"] = (
    weekly_counts["night_orders"]
    / weekly_counts["assigned_users"]
)

weekly_counts.to_csv(
    "experiment_weekly_results.csv",
    index=False
)

# --------------------------------------------------
# CREATE FINAL ANSWER TABLE
# --------------------------------------------------

answers = [
    [
        1,
        "Delivered orders after cleaning",
        q1,
        "COUNT of cleaned delivered orders across all 16 weeks"
    ],
    [
        2,
        "Net GMV by city since launch",
        q2.to_dict(),
        "SUM(GMV + linked negative refund GMV), grouped by city"
    ],
    [
        3,
        "Night order share (%)",
        round(q3, 2),
        "Night delivered orders / all delivered orders * 100"
    ],
    [
        4,
        "AOV night and day",
        q4.round(2).to_dict(),
        "Average GMV grouped by night and day"
    ],
    [
        5,
        "On-time delivery percentage",
        q5.round(2).to_dict(),
        "On-time delivered orders / orders with known delivery time * 100"
    ],
    [
        6,
        "Contribution margin per order",
        {
            "Night": round(float(night_margin_per_order), 2),
            "Day": round(float(day_margin_per_order), 2)
        },
        "Net revenue minus rider, packaging and night store costs"
    ],
    [
        7,
        "City with lowest night margin per order",
        city_night_summary.iloc[0]["city"],
        "City night margin after allocating all enabled store-night costs"
    ],
    [
        8,
        "Night repeat rate (%)",
        round(q8, 2),
        "Customers with 2+ night orders / customers with 1+ night order * 100"
    ],
    [
        9,
        "Refund rate night and day (%)",
        refund_rates["refund_rate_percent"].round(2).to_dict(),
        "Absolute refunded GMV / gross GMV * 100"
    ],
    [
        10,
        "Duplicate order rows removed",
        q10,
        "Duplicate order ID rows removed from raw data"
    ],
    [
        11,
        "Raw UTC timestamp rows",
        q11,
        "Raw timestamps ending with Z"
    ],
    [
        12,
        "Experiment night orders per assigned user",
        {**experiment_summary["orders_per_user"].round(4).to_dict(), "lift_percent": round(float(lift), 2)},
        "Night orders divided by all assigned users in each group"
    ]
]

answer_table = pd.DataFrame(
    answers,
    columns=[
        "Question",
        "Business Question",
        "Answer",
        "Query / Method"
    ]
)

answer_table.to_csv("answers.csv", index=False)

# --------------------------------------------------
# PRINT RESULTS
# --------------------------------------------------

print("\n" + "=" * 60)
print("12 BUSINESS QUESTIONS - ANSWERS")
print("=" * 60)

for _, row in answer_table.iterrows():
    print("\nQuestion", row["Question"], "-", row["Business Question"])
    print("Answer:", row["Answer"])
    print("Method:", row["Query / Method"])

print("\nCITY NIGHT MARGIN")
print(city_night_summary.round(2).to_string(index=False))

print("\nEXPERIMENT SUMMARY")
print(experiment_summary.round(4).to_string())

print("\nEXPERIMENT AOV AND MARGIN")
print(experiment_order_summary.round(2).to_string())

print("\nSTATISTICAL TEST")
print("Free delivery mean:", round(free.mean(), 4))
print("Control mean:", round(control.mean(), 4))
print("Percentage lift:", round(lift, 2), "%")
print("95% confidence interval:", round(ci_low, 4), "to", round(ci_high, 4))
print("Welch t-test p-value:", test_result.pvalue)

print("\nTOTAL NIGHT STORE COST:", total_night_store_cost)

print("\nFILES CREATED:")
print("answers.csv")
print("city_net_gmv.csv")
print("city_night_margin.csv")
print("refund_rate_summary.csv")
print("experiment_summary.csv")
print("experiment_weekly_results.csv")

print("\n" + "=" * 60)
print("BUSINESS ANALYSIS COMPLETED")
print("=" * 60)
