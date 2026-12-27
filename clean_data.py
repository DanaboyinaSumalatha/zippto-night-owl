
import pandas as pd
import os

# 1. Load original dataset
file_path = "1797833337810-zippto_night_owl_v1.1/orders.csv"
orders = pd.read_csv(file_path)

print("=" * 55)
print("ZIPTO NIGHT OWL - DATA CLEANING")
print("=" * 55)

raw_count = len(orders)
print("\n1. Raw rows:", raw_count)

# 2. Check duplicates
exact_duplicates = orders.duplicated().sum()
duplicate_order_rows = orders.duplicated(subset="order_id").sum()

print("\n2. Exact duplicate rows:", exact_duplicates)
print("3. Duplicate order ID rows:", duplicate_order_rows)

# 3. Standardize city names
city_mapping = {
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad"
}

orders["city"] = (
    orders["city"]
    .str.strip()
    .str.lower()
    .map(city_mapping)
)

print("\n4. Standardized city names:")
print(orders["city"].value_counts(dropna=False))

# 4. Convert all timestamps to IST
orders["created_at_ist"] = pd.Series(
    index=orders.index, dtype="object"
)

app_mask = orders["source_system"].str.lower() == "app"
legacy_mask = orders["source_system"].str.lower() == "legacy_pos"

app_time = pd.to_datetime(
    orders.loc[app_mask, "created_at"],
    errors="coerce"
)

legacy_time = pd.to_datetime(
    orders.loc[legacy_mask, "created_at"],
    errors="coerce",
    utc=True
)

orders.loc[app_mask, "created_at_ist"] = (
    app_time.dt.tz_localize("Asia/Kolkata").astype(str).values
)

orders.loc[legacy_mask, "created_at_ist"] = (
    legacy_time.dt.tz_convert("Asia/Kolkata").astype(str).values
)

orders["hour_ist"] = pd.to_numeric(
    orders["created_at_ist"].str[11:13],
    errors="coerce"
)

print("\n5. Timestamp conversion:")
print("App timestamps:", app_mask.sum())
print("Legacy UTC timestamps:", legacy_mask.sum())
print("Invalid timestamps:", orders["hour_ist"].isna().sum())

# 5. Remove duplicate order IDs
# Prefer app record when both app and legacy records exist.
orders["source_priority"] = orders["source_system"].map({
    "app": 0,
    "legacy_pos": 1
}).fillna(2)

orders = orders.sort_values("source_priority")
orders = orders.drop_duplicates(
    subset="order_id",
    keep="first"
)

print("\n6. Rows after duplicate removal:", len(orders))
print("Duplicate rows removed:", raw_count - len(orders))

# 6. Remove test orders
test_count = orders["is_test"].sum()
orders = orders[orders["is_test"] == False].copy()

print("\n7. Test orders removed:", test_count)
print("Rows after test order removal:", len(orders))

# 7. Separate delivered orders and refunds
delivered = orders[
    orders["status"] == "DELIVERED"
].copy()

refunds = orders[
    orders["status"] == "REFUNDED"
].copy()

# Link refund rows to their original order ID
refunds["original_order_id"] = (
    refunds["order_id"].str.replace(r"-R$", "", regex=True)
)

# 8. Validate cleaned data
print("\n8. Final validation:")
print("Delivered orders:", len(delivered))
print("Refund rows:", len(refunds))
print("Duplicate IDs in delivered:", delivered["order_id"].duplicated().sum())
print("Duplicate IDs in refunds:", refunds["order_id"].duplicated().sum())
print("Missing city values:", delivered["city"].isna().sum())
print("Missing IST hour values:", delivered["hour_ist"].isna().sum())

# 9. Save cleaned files
delivered = delivered.drop(columns=["source_priority"])
refunds = refunds.drop(columns=["source_priority"])

delivered.to_csv("cleaned_orders.csv", index=False)
refunds.to_csv("cleaned_refunds.csv", index=False)

print("\n9. Files created successfully:")
print("cleaned_orders.csv")
print("cleaned_refunds.csv")

print("\n" + "=" * 55)
print("DATA CLEANING COMPLETED")
print("=" * 55)
