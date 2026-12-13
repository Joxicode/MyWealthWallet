from decimal import Decimal

def money(value, currency="₦"):
    try:
        return f"{currency}{float(value):,.2f}"
    except (TypeError, ValueError):
        return f"{currency}0.00"

def calculate_summary(transactions, assets):
    venture = sum(float(x.get("amount", 0)) for x in transactions if x.get("kind") == "venture")
    expense = sum(float(x.get("amount", 0)) for x in transactions if x.get("kind") == "expense")
    reserve_in = sum(float(x.get("amount", 0)) for x in transactions if x.get("kind") == "reserve_in")
    reserve_out = sum(float(x.get("amount", 0)) for x in transactions if x.get("kind") == "reserve_out")
    asset_value = sum(float(x.get("quantity", 0)) * float(x.get("current_price", 0)) for x in assets)
    reserve = asset_value + reserve_in - reserve_out
    # Net position is a tracking estimate based on recorded Venture, Expense and Reserve activity.
    # Available balance: money still outside Reserve (income minus expenses, minus what was moved into Reserve).
    available = venture - expense - reserve_in + reserve_out
    # Net position = available + reserve, so moving money into Reserve never changes it; only expenses reduce it.
    net = available + reserve
    return {"venture": venture, "expense": expense, "reserve": reserve, "available": available, "net": net}

def group_expenses(items):
    result = {}
    for item in items:
        category = item.get("category") or "Uncategorized"
        result[category] = result.get(category, 0) + float(item.get("amount", 0))
    return result
