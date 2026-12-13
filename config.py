import os

APP_NAME = "MyWealth Wallet"
PRIMARY_CURRENCY = os.getenv("PRIMARY_CURRENCY", "NGN")
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "").strip()
