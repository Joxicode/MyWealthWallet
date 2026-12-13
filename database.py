
from supabase import create_client
from config import SUPABASE_URL, SUPABASE_ANON_KEY


class Database:
    def __init__(self):
        self.client = None
        self.user = None
        self.profile = None
        self.wallet = None

        self.ready = bool(SUPABASE_URL and SUPABASE_ANON_KEY)

        if self.ready:
            self.client = create_client(
                SUPABASE_URL,
                SUPABASE_ANON_KEY
            )

    # -----------------------------------------
    # SIGN UP
    # -----------------------------------------

    def sign_up(self, email, password, full_name):
        email = (email or "").strip().lower()
        full_name = (full_name or "").strip()

        if not full_name:
            raise ValueError("Enter your full name.")

        if not email or "@" not in email:
            raise ValueError("Enter a valid email address.")

        if not password or len(password) < 8:
            raise ValueError(
                "Password must contain at least 8 characters."
            )

        response = self.client.auth.sign_up({
            "email": email,
            "password": password,
            "options": {
                "data": {
                    "app_source": "mywealth",
                    "full_name": full_name
                }
            }
        })

        if not getattr(response, "user", None):
            raise RuntimeError(
                "Supabase did not return a user. "
                "Check your Supabase Auth settings."
            )

        return response

    # -----------------------------------------
    # SIGN IN
    # -----------------------------------------

    def sign_in(self, email, password):
        email = (email or "").strip().lower()

        if not email or not password:
            raise ValueError(
                "Enter your email address and password."
            )

        response = self.client.auth.sign_in_with_password({
            "email": email,
            "password": password
        })

        user = getattr(response, "user", None)

        if not user:
            raise RuntimeError(
                "Sign-in failed. Check your email and password."
            )

        self.user = user

        try:
            # Confirm that this account belongs to MyWealth.
            profile_response = (
                self.client.table("mw_profiles")
                .select("*")
                .eq("id", user.id)
                .limit(1)
                .execute()
            )

            profiles = profile_response.data or []

            if not profiles:
                self.user = None
                self.profile = None
                self.wallet = None

                raise RuntimeError(
                    "Your login succeeded, but your MyWealth "
                    "profile has not been created. This may be "
                    "an account registered before MyWealth "
                    "signup metadata was enabled. Contact the "
                    "administrator for account setup."
                )

            self.profile = profiles[0]

            # Retrieve the user's MyWealth wallet.
            wallet_response = (
                self.client.table("mw_wallets")
                .select("*")
                .eq("user_id", user.id)
                .limit(1)
                .execute()
            )

            wallets = wallet_response.data or []

            if not wallets:
                self.user = None
                self.profile = None
                self.wallet = None

                raise RuntimeError(
                    "Your MyWealth wallet has not been created. "
                    "Please contact the administrator."
                )

            self.wallet = wallets[0]

            return {
                "id": user.id,
                "email": user.email or email,
                "full_name": self.profile.get("full_name", ""),
                "wallet_balance": self.wallet.get("balance", 0)
            }

        except Exception:
            self.user = None
            self.profile = None
            self.wallet = None

            # End the session if MyWealth account validation fails.
            try:
                self.client.auth.sign_out()
            except Exception:
                pass

            raise

    # -----------------------------------------
    # SIGN OUT
    # -----------------------------------------

    def sign_out(self):
        if self.client:
            try:
                self.client.auth.sign_out()
            finally:
                self.user = None
                self.profile = None
                self.wallet = None

    # -----------------------------------------
    # USER ID
    # -----------------------------------------

    def _uid(self):
        if not self.user:
            raise RuntimeError(
                "Your session is not active. Please sign in again."
            )

        return self.user.id

    # -----------------------------------------
    # MYWEALTH PROFILE
    # -----------------------------------------

    def get_profile(self):
        response = (
            self.client.table("mw_profiles")
            .select("*")
            .eq("id", self._uid())
            .limit(1)
            .execute()
        )

        records = response.data or []
        return records[0] if records else None

    # -----------------------------------------
    # MYWEALTH WALLET
    # -----------------------------------------

    def get_wallet(self):
        response = (
            self.client.table("mw_wallets")
            .select("*")
            .eq("user_id", self._uid())
            .limit(1)
            .execute()
        )

        records = response.data or []
        return records[0] if records else None

    # -----------------------------------------
    # VENTURE / EXPENSE / RESERVE RECORDS
    # -----------------------------------------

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

        return (
            self.client.table("wealth_transactions")
            .insert(payload)
            .execute()
        )

    # -----------------------------------------
    # ASSETS
    # -----------------------------------------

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

        return (
            self.client.table("wealth_assets")
            .insert(payload)
            .execute()
        )
