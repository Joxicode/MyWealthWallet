
import flet as ft
from datetime import date
from decimal import Decimal, InvalidOperation

from config import APP_NAME, PRIMARY_CURRENCY
from database import Database
from finance import money, calculate_summary, group_expenses


NAVY = "#10243A"
BLUE = "#2563EB"
GREEN = "#16845B"
ORANGE = "#C46A32"
BG = "#F4F7FB"
MUTED = "#718096"
WHITE = "#FFFFFF"
RED = "#B42318"
BORDER = "#E8EDF4"


def main(page: ft.Page):
    page.title = APP_NAME
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = BG
    page.padding = 0
    page.window_min_width = 360
    page.window_min_height = 640

    db = Database()

    state = {
        "user": None,
        "section": "Dashboard",
        "transactions": [],
        "assets": [],
        "busy": False,
    }

    # =========================================
    # GENERAL HELPERS
    # =========================================

    def snack(message, error=False):
        page.snack_bar = ft.SnackBar(
            content=ft.Text(str(message)),
            bgcolor=RED if error else GREEN,
        )
        page.snack_bar.open = True
        page.update()

    def close_dialog():
        try:
            page.pop_dialog()
        except Exception:
            pass

    def refresh_data():
        state["transactions"] = db.list_transactions() or []
        state["assets"] = db.list_assets() or []

    def header(title, subtitle=""):
        controls = [
            ft.Text(
                title,
                size=25,
                weight=ft.FontWeight.BOLD,
                color=NAVY,
            )
        ]

        if subtitle:
            controls.append(
                ft.Text(subtitle, size=12, color=MUTED)
            )

        return ft.Column(controls, spacing=3)

    def metric(title, value, icon, color):
        return ft.Container(
            content=ft.Row(
                [
                    ft.Container(
                        content=ft.Icon(icon, color=color, size=22),
                        bgcolor=f"{color}18",
                        padding=10,
                        border_radius=12,
                    ),
                    ft.Column(
                        [
                            ft.Text(title, size=11, color=MUTED),
                            ft.Text(
                                str(value),
                                size=18,
                                weight=ft.FontWeight.BOLD,
                                color=NAVY,
                            ),
                        ],
                        spacing=3,
                        expand=True,
                    ),
                ],
                spacing=10,
            ),
            bgcolor=WHITE,
            padding=14,
            border_radius=16,
            border=ft.border.all(1, BORDER),
            expand=True,
        )

    def panel(content, padding=16):
        return ft.Container(
            content=content,
            bgcolor=WHITE,
            padding=padding,
            border_radius=16,
            border=ft.border.all(1, BORDER),
        )

    def parse_amount(value, field_name="Amount", allow_zero=False):
        raw = (value or "").strip().replace(",", "")

        if not raw:
            raise ValueError(f"Enter {field_name.lower()}.")

        try:
            number = Decimal(raw)
        except InvalidOperation:
            raise ValueError(f"Enter a valid {field_name.lower()}.")

        if not number.is_finite():
            raise ValueError(f"Enter a valid {field_name.lower()}.")

        if number < 0 or (number == 0 and not allow_zero):
            raise ValueError(
                f"{field_name} must be "
                f"{'zero or greater' if allow_zero else 'greater than zero'}."
            )

        return number

    def safe_float(value):
        try:
            return float(value or 0)
        except (TypeError, ValueError):
            return 0.0

    # =========================================
    # TRANSACTION DIALOG
    # =========================================

    def add_transaction_dialog(kind):

        title_map = {
            "venture": "Record Venture income",
            "expense": "Record Expense",
            "reserve_in": "Move money into Reserve",
            "reserve_out": "Withdraw from Reserve",
        }

        if kind not in title_map:
            snack("Invalid transaction type.", True)
            return

        amount = ft.TextField(
            label=f"Amount ({PRIMARY_CURRENCY})",
            keyboard_type=ft.KeyboardType.NUMBER,
        )

        if kind == "venture":
            categories = [
                "Client project",
                "Software development",
                "Teaching / training",
                "Business revenue",
                "Remote work",
                "Other income",
            ]
            default_category = "Client project"

        elif kind == "expense":
            categories = ["Personal", "Family", "Charity"]
            default_category = "Personal"

        else:
            categories = [
                "Cash savings",
                "Emergency fund",
                "Crypto investment",
                "Other reserve",
            ]
            default_category = "Cash savings"

        category = ft.Dropdown(
            label="Category",
            options=[
                ft.dropdown.Option(item)
                for item in categories
            ],
            value=default_category,
        )

        description = ft.TextField(
            label="Description / source",
            multiline=True,
            min_lines=1,
            max_lines=3,
        )

        when = ft.TextField(
            label="Date (YYYY-MM-DD)",
            value=date.today().isoformat(),
        )

        save_button = ft.FilledButton(
            "Save",
            bgcolor=BLUE,
            color=WHITE,
        )

        def save(e):
            save_button.disabled = True
            page.update()

            try:
                value = parse_amount(amount.value)

                transaction_date = (when.value or "").strip()

                try:
                    date.fromisoformat(transaction_date)
                except ValueError:
                    raise ValueError(
                        "Enter a valid date in YYYY-MM-DD format."
                    )

                if not category.value:
                    raise ValueError("Select a category.")

                db.add_transaction({
                    "kind": kind,
                    "category": category.value,
                    "amount": float(value),
                    "description": (description.value or "").strip(),
                    "occurred_on": transaction_date,
                    "currency": PRIMARY_CURRENCY,
                })

                close_dialog()
                refresh_data()
                render()
                snack("Transaction saved successfully.")

            except (InvalidOperation, ValueError) as ex:
                save_button.disabled = False
                snack(str(ex), True)

            except Exception as ex:
                save_button.disabled = False
                snack(f"Could not save transaction: {ex}", True)

        save_button.on_click = save

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(title_map[kind]),
                content=ft.Column(
                    [
                        amount,
                        category,
                        description,
                        when,
                    ],
                    tight=True,
                    width=340,
                    scroll=ft.ScrollMode.AUTO,
                ),
                actions=[
                    ft.TextButton(
                        "Cancel",
                        on_click=lambda e: close_dialog(),
                    ),
                    save_button,
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    # =========================================
    # ADD ASSET DIALOG
    # =========================================

    def add_asset_dialog():

        name = ft.TextField(
            label="Asset name (e.g. Bitcoin, USDT)"
        )

        symbol = ft.TextField(
            label="Symbol (e.g. BTC, USDT)"
        )

        quantity = ft.TextField(
            label="Quantity",
            keyboard_type=ft.KeyboardType.NUMBER,
        )

        price = ft.TextField(
            label=f"Current price per unit ({PRIMARY_CURRENCY})",
            keyboard_type=ft.KeyboardType.NUMBER,
        )

        cost = ft.TextField(
            label=f"Average purchase price per unit ({PRIMARY_CURRENCY})",
            keyboard_type=ft.KeyboardType.NUMBER,
        )

        asset_type = ft.Dropdown(
            label="Asset type",
            value="Crypto",
            options=[
                ft.dropdown.Option("Crypto"),
                ft.dropdown.Option("Cash savings"),
                ft.dropdown.Option("Other investment"),
            ],
        )

        save_button = ft.FilledButton(
            "Save asset",
            bgcolor=BLUE,
            color=WHITE,
        )

        def save(e):
            save_button.disabled = True
            page.update()

            try:
                asset_name = (name.value or "").strip()

                if not asset_name:
                    raise ValueError("Enter the asset name.")

                q = parse_amount(
                    quantity.value,
                    "Quantity",
                    allow_zero=True,
                )

                p = parse_amount(
                    price.value,
                    "Current price",
                    allow_zero=True,
                )

                c = parse_amount(
                    cost.value,
                    "Average purchase price",
                    allow_zero=True,
                )

                db.add_asset({
                    "asset_name": asset_name,
                    "symbol": (symbol.value or "").strip().upper(),
                    "asset_type": asset_type.value or "Other investment",
                    "quantity": float(q),
                    "current_price": float(p),
                    "average_cost": float(c),
                })

                close_dialog()
                refresh_data()
                render()
                snack("Reserve asset saved successfully.")

            except (InvalidOperation, ValueError) as ex:
                save_button.disabled = False
                snack(str(ex), True)

            except Exception as ex:
                save_button.disabled = False
                snack(f"Could not save asset: {ex}", True)

        save_button.on_click = save

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Add Reserve asset"),
                content=ft.Column(
                    [
                        asset_type,
                        name,
                        symbol,
                        quantity,
                        price,
                        cost,
                    ],
                    tight=True,
                    width=340,
                    scroll=ft.ScrollMode.AUTO,
                ),
                actions=[
                    ft.TextButton(
                        "Cancel",
                        on_click=lambda e: close_dialog(),
                    ),
                    save_button,
                ],
            )
        )

    # =========================================
    # AUTHENTICATION SCREEN
    # =========================================

    def auth_screen(is_signup=False, message="", is_error=False):

        page.controls.clear()

        full_name = ft.TextField(
            label="Full name",
            width=320,
            autofocus=True,
            capitalization=ft.TextCapitalization.WORDS,
        )

        email = ft.TextField(
            label="Email address",
            keyboard_type=ft.KeyboardType.EMAIL,
            autofocus=not is_signup,
            width=320,
        )

        password = ft.TextField(
            label="Password (minimum 8 characters)",
            password=True,
            can_reveal_password=True,
            width=320,
        )

        confirm_password = ft.TextField(
            label="Confirm password",
            password=True,
            can_reveal_password=True,
            width=320,
        )

        status = ft.Text(
            message,
            color=RED if is_error else (GREEN if message else MUTED),
            size=12,
            text_align=ft.TextAlign.CENTER,
        )

        submit_button = ft.FilledButton(
            "Create account" if is_signup else "Sign in",
            width=320,
            bgcolor=BLUE,
            color=WHITE,
        )

        def open_login(e=None):
            if state["busy"]:
                return
            auth_screen(False)

        def open_signup(e=None):
            if state["busy"]:
                return
            auth_screen(True)

        def submit(e):

            if state["busy"]:
                return

            email_value = (email.value or "").strip().lower()
            password_value = password.value or ""

            if not email_value or "@" not in email_value:
                status.value = "Enter a valid email address."
                status.color = ORANGE
                page.update()
                return

            if not password_value:
                status.value = "Enter your password."
                status.color = ORANGE
                page.update()
                return

            name_value = ""

            if is_signup:

                name_value = (full_name.value or "").strip()

                if not name_value:
                    status.value = "Enter your full name."
                    status.color = ORANGE
                    page.update()
                    return

                if len(password_value) < 8:
                    status.value = "Use a password with at least 8 characters."
                    status.color = ORANGE
                    page.update()
                    return

                if password_value != (confirm_password.value or ""):
                    status.value = "Your passwords do not match."
                    status.color = ORANGE
                    page.update()
                    return

            state["busy"] = True
            submit_button.disabled = True
            submit_button.text = "Please wait..."

            status.value = "Connecting securely..."
            status.color = MUTED
            page.update()

            try:

                if is_signup:

                    response = db.sign_up(
                        email_value,
                        password_value,
                        name_value,
                    )

                    created_user = getattr(response, "user", None)

                    if not created_user:
                        raise RuntimeError(
                            "Supabase did not return a new account. "
                            "Check your Supabase authentication settings."
                        )

                    auth_screen(
                        False,
                        "Account created successfully. Check your email "
                        "for a verification link if confirmation is enabled, "
                        "then sign in.",
                    )
                    return

                user = db.sign_in(
                    email_value,
                    password_value,
                )

                state["user"] = user
                state["section"] = "Dashboard"

                refresh_data()
                render()

            except Exception as ex:

                status.value = str(ex) or "Authentication failed."
                status.color = ORANGE

                submit_button.disabled = False
                submit_button.text = (
                    "Create account" if is_signup else "Sign in"
                )

                page.update()

            finally:
                state["busy"] = False

        submit_button.on_click = submit

        form_controls = [
            ft.Container(
                content=ft.Icon(
                    ft.Icons.ACCOUNT_BALANCE_WALLET,
                    size=38,
                    color=WHITE,
                ),
                bgcolor=BLUE,
                padding=16,
                border_radius=16,
            ),

            ft.Text(
                APP_NAME,
                size=27,
                weight=ft.FontWeight.BOLD,
                color=NAVY,
            ),

            ft.Text(
                "Earn through Venture. Build through Reserve. "
                "Live and give through Expense.",
                color=MUTED,
                size=12,
                text_align=ft.TextAlign.CENTER,
            ),

            ft.Container(height=4),

            ft.Text(
                "Create your account" if is_signup else "Welcome back",
                size=20,
                weight=ft.FontWeight.BOLD,
                color=NAVY,
            ),
        ]

        if is_signup:
            form_controls.append(full_name)

        form_controls.extend([
            email,
            password,
        ])

        if is_signup:
            form_controls.append(confirm_password)

        form_controls.extend([
            submit_button,

            ft.TextButton(
                "Already have an account? Sign in"
                if is_signup
                else "New here? Create an account",
                on_click=open_login if is_signup else open_signup,
            ),

            status,

            ft.Text(
                "Private account access. Your financial records are "
                "protected by Supabase Row Level Security.",
                size=10,
                color=MUTED,
                text_align=ft.TextAlign.CENTER,
            ),
        ])

        page.add(
            ft.Container(
                content=ft.Column(
                    form_controls,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=13,
                    width=340,
                    scroll=ft.ScrollMode.AUTO,
                ),
                alignment=ft.Alignment.CENTER,
                expand=True,
                padding=24,
            )
        )

        page.update()

    # =========================================
    # DASHBOARD
    # =========================================

    def dashboard_view():

        summary = calculate_summary(
            state["transactions"],
            state["assets"],
        )

        cards = ft.ResponsiveRow(
            [
                ft.Container(
                    metric(
                        "Venture income",
                        money(summary["venture"]),
                        ft.Icons.TRENDING_UP,
                        GREEN,
                    ),
                    col={"xs": 12, "sm": 6},
                ),

                ft.Container(
                    metric(
                        "Reserve value",
                        money(summary["reserve"]),
                        ft.Icons.SAVINGS,
                        BLUE,
                    ),
                    col={"xs": 12, "sm": 6},
                ),

                ft.Container(
                    metric(
                        "Expense utilized",
                        money(summary["expense"]),
                        ft.Icons.TRENDING_DOWN,
                        ORANGE,
                    ),
                    col={"xs": 12, "sm": 6},
                ),

                ft.Container(
                    metric(
                        "Estimated net position",
                        money(summary["net"]),
                        ft.Icons.ACCOUNT_BALANCE,
                        NAVY,
                    ),
                    col={"xs": 12, "sm": 6},
                ),
            ],
            run_spacing=10,
            spacing=10,
        )

        actions = ft.ResponsiveRow(
            [
                ft.Container(
                    ft.FilledButton(
                        "＋ Venture income",
                        on_click=lambda e: add_transaction_dialog("venture"),
                        bgcolor=BLUE,
                        color=WHITE,
                        expand=True,
                    ),
                    col={"xs": 6, "sm": 3},
                ),

                ft.Container(
                    ft.OutlinedButton(
                        "− Expense",
                        on_click=lambda e: add_transaction_dialog("expense"),
                        expand=True,
                    ),
                    col={"xs": 6, "sm": 3},
                ),

                ft.Container(
                    ft.OutlinedButton(
                        "＋ Reserve",
                        on_click=lambda e: add_transaction_dialog("reserve_in"),
                        expand=True,
                    ),
                    col={"xs": 6, "sm": 3},
                ),

                ft.Container(
                    ft.OutlinedButton(
                        "Add asset",
                        on_click=lambda e: add_asset_dialog(),
                        expand=True,
                    ),
                    col={"xs": 6, "sm": 3},
                ),
            ],
            spacing=8,
            run_spacing=8,
        )

        recent = sorted(
            state["transactions"],
            key=lambda x: x.get("occurred_on", ""),
            reverse=True,
        )[:7]

        rows = []

        for item in recent:

            kind = item.get("kind", "")

            sign = (
                "+" if kind == "venture"
                else "−" if kind == "expense"
                else "↔"
            )

            color = (
                GREEN if kind == "venture"
                else ORANGE if kind == "expense"
                else BLUE
            )

            rows.append(
                ft.ListTile(
                    leading=ft.CircleAvatar(
                        content=ft.Text(sign, color=WHITE),
                        bgcolor=color,
                    ),
                    title=ft.Text(
                        item.get("category") or kind,
                        weight=ft.FontWeight.W_500,
                    ),
                    subtitle=ft.Text(
                        f'{item.get("occurred_on", "")} · '
                        f'{item.get("description", "")}',
                        size=11,
                        color=MUTED,
                    ),
                    trailing=ft.Text(
                        money(item.get("amount", 0)),
                        weight=ft.FontWeight.BOLD,
                        color=color,
                    ),
                )
            )

        return ft.Column(
            [
                header(
                    "Your financial overview",
                    "A clear view of money earned, preserved, invested and utilized.",
                ),

                cards,
                actions,

                panel(
                    ft.Column(
                        [
                            ft.Text(
                                "Recent activity",
                                size=16,
                                weight=ft.FontWeight.BOLD,
                                color=NAVY,
                            ),

                            *(
                                rows
                                if rows
                                else [
                                    ft.Text(
                                        "No transactions yet. "
                                        "Record your first Venture income.",
                                        color=MUTED,
                                    )
                                ]
                            ),
                        ],
                        spacing=4,
                    )
                ),
            ],
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    # =========================================
    # VENTURE
    # =========================================

    def venture_view():

        items = [
            x for x in state["transactions"]
            if x.get("kind") == "venture"
        ]

        total = sum(
            safe_float(x.get("amount"))
            for x in items
        )

        return section_list(
            "Venture",
            "Money coming in from work, services and productive activities.",
            items,
            f"Total recorded income: {money(total)}",
            lambda e: add_transaction_dialog("venture"),
            "Record income",
        )

    # =========================================
    # EXPENSE
    # =========================================

    def expense_view():

        items = [
            x for x in state["transactions"]
            if x.get("kind") == "expense"
        ]

        total = sum(
            safe_float(x.get("amount"))
            for x in items
        )

        groups = group_expenses(items)

        group_controls = [
            ft.ListTile(
                title=ft.Text(k),
                trailing=ft.Text(
                    money(v),
                    weight=ft.FontWeight.BOLD,
                ),
            )
            for k, v in groups.items()
        ]

        return ft.Column(
            [
                header(
                    "Expense",
                    "Money utilized for personal, family and charity purposes.",
                ),

                metric(
                    "Total utilized",
                    money(total),
                    ft.Icons.RECEIPT_LONG,
                    ORANGE,
                ),

                panel(
                    ft.Column(
                        [
                            ft.Text(
                                "Spending by purpose",
                                weight=ft.FontWeight.BOLD,
                            ),

                            *(
                                group_controls
                                or [
                                    ft.Text(
                                        "No expenses recorded.",
                                        color=MUTED,
                                    )
                                ]
                            ),
                        ],
                        spacing=2,
                    )
                ),

                transaction_list(items),

                ft.FilledButton(
                    "Record expense",
                    icon=ft.Icons.ADD,
                    on_click=lambda e: add_transaction_dialog("expense"),
                    bgcolor=ORANGE,
                    color=WHITE,
                ),
            ],
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    # =========================================
    # RESERVE
    # =========================================

    def reserve_view():

        assets = state["assets"]

        asset_total = sum(
            safe_float(x.get("quantity"))
            * safe_float(x.get("current_price"))
            for x in assets
        )

        reserve_in = sum(
            safe_float(x.get("amount"))
            for x in state["transactions"]
            if x.get("kind") == "reserve_in"
        )

        reserve_out = sum(
            safe_float(x.get("amount"))
            for x in state["transactions"]
            if x.get("kind") == "reserve_out"
        )

        asset_rows = []

        for asset in assets:

            quantity_value = safe_float(asset.get("quantity"))
            current_price = safe_float(asset.get("current_price"))
            average_cost = safe_float(asset.get("average_cost"))

            value = quantity_value * current_price
            cost_value = quantity_value * average_cost
            pnl = value - cost_value

            asset_name = asset.get("asset_name", "Unnamed asset")
            symbol = asset.get("symbol") or asset_name[:1]

            asset_rows.append(
                ft.ListTile(
                    leading=ft.CircleAvatar(
                        content=ft.Text(symbol[:3], size=10),
                        bgcolor="#E7F0FF",
                    ),

                    title=ft.Text(
                        asset_name,
                        weight=ft.FontWeight.BOLD,
                    ),

                    subtitle=ft.Text(
                        f'{asset.get("quantity", 0)} '
                        f'{asset.get("symbol", "")} · '
                        f'{asset.get("asset_type", "")}',
                        size=11,
                        color=MUTED,
                    ),

                    trailing=ft.Column(
                        [
                            ft.Text(
                                money(value),
                                weight=ft.FontWeight.BOLD,
                            ),

                            ft.Text(
                                ("+" if pnl >= 0 else "") + money(pnl),
                                size=11,
                                color=GREEN if pnl >= 0 else ORANGE,
                            ),
                        ],
                        spacing=1,
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                )
            )

        return ft.Column(
            [
                header(
                    "Reserve",
                    "Money stored, savings held and investments in crypto assets.",
                ),

                ft.ResponsiveRow(
                    [
                        ft.Container(
                            metric(
                                "Asset value",
                                money(asset_total),
                                ft.Icons.SAVINGS,
                                BLUE,
                            ),
                            col={"xs": 12, "sm": 6},
                        ),

                        ft.Container(
                            metric(
                                "Cash moved in",
                                money(reserve_in - reserve_out),
                                ft.Icons.ACCOUNT_BALANCE,
                                GREEN,
                            ),
                            col={"xs": 12, "sm": 6},
                        ),
                    ],
                    spacing=10,
                ),

                ft.Row(
                    [
                        ft.FilledButton(
                            "Add asset",
                            icon=ft.Icons.ADD,
                            on_click=lambda e: add_asset_dialog(),
                            bgcolor=BLUE,
                            color=WHITE,
                            expand=True,
                        ),

                        ft.OutlinedButton(
                            "Record cash into Reserve",
                            on_click=lambda e: add_transaction_dialog("reserve_in"),
                            expand=True,
                        ),
                    ],
                    wrap=True,
                ),

                ft.OutlinedButton(
                    "Record Reserve withdrawal",
                    on_click=lambda e: add_transaction_dialog("reserve_out"),
                ),

                panel(
                    ft.Column(
                        [
                            ft.Text(
                                "Savings & investment holdings",
                                weight=ft.FontWeight.BOLD,
                                size=16,
                            ),

                            *(
                                asset_rows
                                or [
                                    ft.Text(
                                        "No assets yet. Add cash savings or a crypto holding.",
                                        color=MUTED,
                                    )
                                ]
                            ),
                        ],
                        spacing=3,
                    )
                ),
            ],
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    # =========================================
    # TRANSACTION HISTORY
    # =========================================

    def transaction_list(items):

        if not items:
            return panel(
                ft.Text("No records yet.", color=MUTED)
            )

        sorted_items = sorted(
            items,
            key=lambda x: x.get("occurred_on", ""),
            reverse=True,
        )

        return panel(
            ft.Column(
                [
                    ft.Text(
                        "Transaction history",
                        weight=ft.FontWeight.BOLD,
                        size=16,
                    ),

                    *[
                        ft.ListTile(
                            leading=ft.Icon(
                                ft.Icons.CIRCLE,
                                color=(
                                    ORANGE
                                    if x.get("kind") == "expense"
                                    else GREEN
                                    if x.get("kind") == "venture"
                                    else BLUE
                                ),
                            ),

                            title=ft.Text(
                                x.get("category") or x.get("kind", "")
                            ),

                            subtitle=ft.Text(
                                f'{x.get("occurred_on", "")} · '
                                f'{x.get("description", "")}',
                                size=11,
                            ),

                            trailing=ft.Text(
                                money(x.get("amount", 0)),
                                weight=ft.FontWeight.BOLD,
                            ),
                        )
                        for x in sorted_items
                    ],
                ],
                spacing=0,
            )
        )

    # =========================================
    # SECTION LIST
    # =========================================

    def section_list(
        title,
        subtitle,
        items,
        total_label,
        add_action,
        button_label="Record income",
    ):

        return ft.Column(
            [
                header(title, subtitle),

                panel(
                    ft.Text(
                        total_label,
                        weight=ft.FontWeight.BOLD,
                        color=NAVY,
                    )
                ),

                ft.FilledButton(
                    button_label,
                    icon=ft.Icons.ADD,
                    on_click=add_action,
                    bgcolor=BLUE,
                    color=WHITE,
                ),

                transaction_list(items),
            ],
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    # =========================================
    # REPORTS
    # =========================================

    def reports_view():

        summary = calculate_summary(
            state["transactions"],
            state["assets"],
        )

        groups = group_expenses(
            [
                x for x in state["transactions"]
                if x.get("kind") == "expense"
            ]
        )

        expense_rows = [
            ft.Row(
                [
                    ft.Text(k, expand=True),
                    ft.Text(
                        money(v),
                        weight=ft.FontWeight.BOLD,
                    ),
                ]
            )
            for k, v in groups.items()
        ]

        return ft.Column(
            [
                header(
                    "Reports",
                    "Your financial position from recorded activity.",
                ),

                panel(
                    ft.Column(
                        [
                            ft.Text("Venture", color=MUTED),

                            ft.Text(
                                money(summary["venture"]),
                                size=22,
                                weight=ft.FontWeight.BOLD,
                            ),

                            ft.Divider(),

                            ft.Text("Reserve assets", color=MUTED),

                            ft.Text(
                                money(summary["reserve"]),
                                size=22,
                                weight=ft.FontWeight.BOLD,
                            ),

                            ft.Divider(),

                            ft.Text("Expense", color=MUTED),

                            ft.Text(
                                money(summary["expense"]),
                                size=22,
                                weight=ft.FontWeight.BOLD,
                            ),

                            ft.Divider(),

                            ft.Text(
                                "Estimated net position",
                                color=MUTED,
                            ),

                            ft.Text(
                                money(summary["net"]),
                                size=24,
                                weight=ft.FontWeight.BOLD,
                                color=BLUE,
                            ),
                        ],
                        spacing=5,
                    )
                ),

                panel(
                    ft.Column(
                        [
                            ft.Text(
                                "Expense allocation",
                                weight=ft.FontWeight.BOLD,
                            ),

                            *(
                                expense_rows
                                or [
                                    ft.Text(
                                        "No expense data yet.",
                                        color=MUTED,
                                    )
                                ]
                            ),
                        ],
                        spacing=8,
                    )
                ),
            ],
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    # =========================================
    # RELOAD
    # =========================================

    def reload():

        try:
            refresh_data()
            render()

        except Exception as ex:
            snack(f"Could not refresh data: {ex}", True)

    # =========================================
    # SIGN OUT
    # =========================================

    def sign_out():

        try:
            db.sign_out()

        except Exception as ex:
            snack(f"Sign-out warning: {ex}", True)

        finally:
            state["user"] = None
            state["transactions"] = []
            state["assets"] = []
            state["section"] = "Dashboard"

            auth_screen(
                False,
                "You have signed out successfully.",
            )

    # =========================================
    # MAIN APPLICATION RENDER
    # =========================================

    def render():

        if not state["user"]:
            auth_screen()
            return

        page.controls.clear()

        nav_items = [
            ("Dashboard", ft.Icons.DASHBOARD_OUTLINED),
            ("Venture", ft.Icons.WORK_OUTLINE),
            ("Reserve", ft.Icons.SAVINGS_OUTLINED),
            ("Expense", ft.Icons.RECEIPT_LONG_OUTLINED),
            ("Reports", ft.Icons.QUERY_STATS),
        ]

        content_map = {
            "Dashboard": dashboard_view,
            "Venture": venture_view,
            "Reserve": reserve_view,
            "Expense": expense_view,
            "Reports": reports_view,
        }

        def choose(name):
            state["section"] = name
            render()

        user_name = (
            state["user"].get("full_name")
            or state["user"].get("email", "")
        )

        sidebar = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(
                                ft.Icons.ACCOUNT_BALANCE_WALLET,
                                color=WHITE,
                                size=24,
                            ),

                            ft.Text(
                                "MYWEALTH",
                                color=WHITE,
                                weight=ft.FontWeight.BOLD,
                                size=16,
                            ),
                        ]
                    ),

                    ft.Divider(color="#38516A"),

                    *[
                        ft.Container(
                            content=ft.Row(
                                [
                                    ft.Icon(
                                        icon,
                                        color=(
                                            WHITE
                                            if state["section"] == name
                                            else "#AFC0D0"
                                        ),
                                    ),

                                    ft.Text(
                                        name,
                                        color=(
                                            WHITE
                                            if state["section"] == name
                                            else "#AFC0D0"
                                        ),
                                        weight=(
                                            ft.FontWeight.BOLD
                                            if state["section"] == name
                                            else ft.FontWeight.NORMAL
                                        ),
                                    ),
                                ],
                                spacing=12,
                            ),

                            padding=12,
                            border_radius=10,

                            bgcolor=(
                                "#29435C"
                                if state["section"] == name
                                else None
                            ),

                            on_click=lambda e, n=name: choose(n),
                        )
                        for name, icon in nav_items
                    ],

                    ft.Container(expand=True),

                    ft.Text(
                        user_name,
                        color="#AFC0D0",
                        size=11,
                    ),

                    ft.Text(
                        state["user"].get("email", ""),
                        color="#AFC0D0",
                        size=10,
                    ),

                    ft.TextButton(
                        "Sign out",
                        icon=ft.Icons.LOGOUT,
                        on_click=lambda e: sign_out(),
                    ),
                ],
                spacing=8,
            ),

            bgcolor=NAVY,
            padding=16,
            width=205,
        )

        body = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                state["section"],
                                size=14,
                                color=MUTED,
                            ),

                            ft.IconButton(
                                ft.Icons.REFRESH,
                                tooltip="Refresh",
                                on_click=lambda e: reload(),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),

                    content_map[state["section"]](),
                ],
                expand=True,
                spacing=10,
            ),

            padding=20,
            expand=True,
        )

        page.add(
            ft.Row(
                [
                    sidebar,
                    body,
                ],
                expand=True,
                spacing=0,
            )
        )

        page.update()

    # =========================================
    # SUPABASE CONNECTION CHECK
    # =========================================

    if not db.ready:

        page.add(
            ft.Container(
                content=ft.Column(
                    [
                        ft.Icon(
                            ft.Icons.SETTINGS_SUGGEST,
                            size=42,
                            color=BLUE,
                        ),

                        ft.Text(
                            "Connect MyWealth Wallet to Supabase",
                            size=22,
                            weight=ft.FontWeight.BOLD,
                            text_align=ft.TextAlign.CENTER,
                        ),

                        ft.Text(
                            "Add SUPABASE_URL and SUPABASE_ANON_KEY "
                            "in Render environment variables, then "
                            "restart your application.",
                            color=MUTED,
                            text_align=ft.TextAlign.CENTER,
                        ),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12,
                ),

                alignment=ft.Alignment.CENTER,
                expand=True,
                padding=30,
            )
        )

        return

    auth_screen(False)


if __name__ == "__main__":
    ft.run(main)
