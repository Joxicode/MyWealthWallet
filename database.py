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
        if not email or not password or len(password) < 8:
            raise ValueError("Enter an email and a password of at least 8 characters.")
        return self.client.auth.sign_up({"email": email, "password": password})

    def sign_in(self, email, password):
        if not email or not password:
            raise ValueError("Enter your email and password.")
        result = self.client.auth.sign_in_with_password({"email": email, "password": password})
        self.user = result.user
        return {"id": result.user.id, "email": result.user.email}

    def sign_out(self):
        if self.client:
            self.client.auth.sign_out()
        self.user = None

    def change_password(self, new_password):
        if not new_password or len(new_password) < 8:
            raise ValueError("Use a password of at least 8 characters.")
        self.client.auth.update_user({"password": new_password})

    def _uid(self):
        if not self.user:
            raise RuntimeError("Please sign in again.")
        return self.user.id

    def list_transactions(self):
        response = (self.client.table("wealth_transactions").select("*")
                    .eq("user_id", self._uid()).order("occurred_on", desc=True).execute())
        return response.data or []

    def add_transaction(self, data):
        payload = dict(data)
        payload["user_id"] = self._uid()
        self.client.table("wealth_transactions").insert(payload).execute()

    def list_assets(self):
        response = (self.client.table("wealth_assets").select("*")
                    .eq("user_id", self._uid()).order("created_at", desc=True).execute())
        return response.data or []

    def add_asset(self, data):
        payload = dict(data)
        payload["user_id"] = self._uid()
        self.client.table("wealth_assets").insert(payload).execute()
