from supabase import create_client
from config import SUPABASE_URL, SUPABASE_ANON_KEY


class Database:
    def __init__(self):
        self.client = None
        self.user = None
        self.ready = bool(SUPABASE_URL and SUPABASE_ANON_KEY)
        if self.ready:
            self.client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)

    def sign_up(self, email, password):
        email = (email or "").strip().lower()
        if not email or "@" not in email:
            raise ValueError("Enter a valid email address.")
        if not password or len(password) < 8:
            raise ValueError("Password must contain at least 8 characters.")
        response = self.client.auth.sign_up({
            "email": email,
            "password": password,
        })
        if not getattr(response, "user", None):
            raise RuntimeError("Supabase did not return a user. Check your Supabase Auth settings.")
        return response

    def sign_in(self, email, password):
        email = (email or "").strip().lower()
        if not email or not password:
            raise ValueError("Enter your email address and password.")
        response = self.client.auth.sign_in_with_password({
            "email": email,
            "password": password,
        })
        if not getattr(response, "user", None):
            raise RuntimeError("Sign-in did not return a user. If email confirmation is enabled, verify your email first.")
        self.user = response.user
        return {
            "id": response.user.id,
            "email": response.user.email or email,
        }

    def sign_out(self):
        if self.client:
            self.client.auth.sign_out()
        self.user = None

    def _uid(self):
        if not self.user:
            raise RuntimeError("Your session is not active. Please sign in again.")
        return self.user.id

    def list_transactions(self):
        response = (
            self.client.table("wealth_transactions")
            .select("*")
            .eq("user_id", self._uid())
            .order("occurred_on", desc=True)
            .execute()
        )
        return response.data or []

    def add_transaction(self, data):
        payload = dict(data)
        payload["user_id"] = self._uid()
        self.client.table("wealth_transactions").insert(payload).execute()

    def list_assets(self):
        response = (
            self.client.table("wealth_assets")
            .select("*")
            .eq("user_id", self._uid())
            .order("created_at", desc=True)
            .execute()
        )
        return response.data or []

    def add_asset(self, data):
        payload = dict(data)
        payload["user_id"] = self._uid()
        self.client.table("wealth_assets").insert(payload).execute()
