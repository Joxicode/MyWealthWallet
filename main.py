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

def main(page: ft.Page):
    page.title = APP_NAME
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = BG
    page.padding = 0
    page.window_min_width = 360
    page.window_min_height = 640

    db = Database()
    state = {"user": None, "section": "Dashboard", "transactions": [], "assets": []}

    def snack(message, error=False):
        page.snack_bar = ft.SnackBar(ft.Text(message), bgcolor="#B42318" if error else "#176B4D")
        page.snack_bar.open = True
        page.update()

    def refresh_data():
        state["transactions"] = db.list_transactions()
        state["assets"] = db.list_assets()

    def header(title, subtitle=""):
        return ft.Column([
            ft.Text(title, size=25, weight=ft.FontWeight.BOLD, color=NAVY),
            ft.Text(subtitle, size=12, color=MUTED) if subtitle else ft.Container(height=2)
        ], spacing=3)

    def metric(title, value, icon, color):
        return ft.Container(
            content=ft.Row([
                ft.Container(ft.Icon(icon, color=color, size=22), bgcolor=f"{color}18", padding=10, border_radius=12),
                ft.Column([ft.Text(title, size=11, color=MUTED), ft.Text(value, size=18, weight=ft.FontWeight.BOLD, color=NAVY)], spacing=3, expand=True)
            ], spacing=10),
            bgcolor="white", padding=14, border_radius=16,
            border=ft.border.all(1, "#E8EDF4"), expand=True
        )

    def panel(content, padding=16):
        return ft.Container(content=content, bgcolor="white", padding=padding, border_radius=16,
                            border=ft.border.all(1, "#E8EDF4"))

    def add_transaction_dialog(kind):
        title_map = {
            "venture": "Record Venture income",
            "expense": "Record Expense",
            "reserve_in": "Move money into Reserve",
            "reserve_out": "Withdraw from Reserve",
        }
        amount = ft.TextField(label=f"Amount ({PRIMARY_CURRENCY})", keyboard_type=ft.KeyboardType.NUMBER)
        category = ft.Dropdown(label="Category", options=[
            ft.dropdown.Option(x) for x in (
                ["Client project", "Software development", "Teaching / training", "Business revenue", "Remote work", "Other income"]
                if kind == "venture" else
                ["Personal", "Family", "Charity"]
                if kind == "expense" else
                ["Cash savings", "Emergency fund", "Crypto investment", "Other reserve"]
            )
        ], value=("Client project" if kind == "venture" else "Personal" if kind == "expense" else "Cash savings"))
        description = ft.TextField(label="Description / source", multiline=True, min_lines=1, max_lines=3)
        when = ft.TextField(label="Date (YYYY-MM-DD)", value=date.today().isoformat())
        def save(e):
            try:
                value = Decimal(amount.value.strip().replace(",", ""))
                if value <= 0:
                    raise ValueError("Amount must be greater than zero.")
                date.fromisoformat(when.value.strip())
                db.add_transaction({
                    "kind": kind, "category": category.value,
                    "amount": float(value), "description": description.value or "",
                    "occurred_on": when.value.strip(), "currency": PRIMARY_CURRENCY
                })
                page.pop_dialog()
                refresh_data()
                render()
                snack("Transaction saved.")
            except (InvalidOperation, ValueError) as ex:
                snack(str(ex) or "Enter a valid amount and date.", True)
            except Exception as ex:
                snack(f"Could not save transaction: {ex}", True)
        dlg = ft.AlertDialog(
            modal=True, title=ft.Text(title_map[kind]),
            content=ft.Column([amount, category, description, when], tight=True, width=340, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton("Cancel", on_click=lambda e: page.pop_dialog()),
                     ft.FilledButton("Save", on_click=save)],
            actions_alignment=ft.MainAxisAlignment.END
        )
        page.show_dialog(dlg)

    def add_asset_dialog():
        name = ft.TextField(label="Asset name (e.g. Bitcoin, USDT)")
        symbol = ft.TextField(label="Symbol (e.g. BTC, USDT)")
        quantity = ft.TextField(label="Quantity", keyboard_type=ft.KeyboardType.NUMBER)
        price = ft.TextField(label="Current price per unit (₦)", keyboard_type=ft.KeyboardType.NUMBER)
        cost = ft.TextField(label="Average purchase price per unit (₦)", keyboard_type=ft.KeyboardType.NUMBER)
        asset_type = ft.Dropdown(label="Asset type", value="Crypto", options=[ft.dropdown.Option("Crypto"), ft.dropdown.Option("Cash savings"), ft.dropdown.Option("Other investment")])
        def save(e):
            try:
                q, p, c = Decimal(quantity.value), Decimal(price.value), Decimal(cost.value)
                if q < 0 or p < 0 or c < 0 or not name.value.strip():
                    raise ValueError("Enter valid asset details.")
                db.add_asset({"asset_name": name.value.strip(), "symbol": (symbol.value or "").strip().upper(),
                              "asset_type": asset_type.value, "quantity": float(q),
                              "current_price": float(p), "average_cost": float(c)})
                page.pop_dialog()
                refresh_data()
                render()
                snack("Reserve asset saved.")
            except Exception as ex:
                snack(f"Check asset values: {ex}", True)
        page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Add Reserve asset"),
            content=ft.Column([asset_type, name, symbol, quantity, price, cost], tight=True, width=340, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton("Cancel", on_click=lambda e: page.pop_dialog()), ft.FilledButton("Save asset", on_click=save)]
        ))


    def auth_screen(show_signup=False, message=""):
        # Render a real, separate sign-up or sign-in screen.
        page.controls.clear()
        email = ft.TextField(
            label="Email address",
            keyboard_type=ft.KeyboardType.EMAIL,
            autofocus=True,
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
        status = ft.Text(message, color=ORANGE if message else MUTED, size=12, text_align=ft.TextAlign.CENTER)

        def show_login(e=None):
            auth_screen(False)

        def show_signup(e=None):
            auth_screen(True)

        def submit(e):
            email_value = (email.value or "").strip().lower()
            password_value = password.value or ""
            if not email_value or not password_value:
                status.value = "Enter your email address and password."
                status.color = ORANGE
                page.update()
                return

            try:
                if show_signup:
                    if len(password_value) < 8:
                        raise ValueError("Use a password with at least 8 characters.")
                    if password_value != (confirm_password.value or ""):
                        raise ValueError("Your passwords do not match.")
                    result = db.sign_up(email_value, password_value)
                    # Supabase may require email verification before the first login.
                    auth_screen(
                        False,
                        "Account created. Check your email for a verification link if email confirmation is enabled, then sign in."
                    )
                    return
                else:
                    user = db.sign_in(email_value, password_value)
                    state["user"] = user
                    refresh_data()
                    render()
                    return
            except Exception as ex:
                status.value = str(ex) or "Authentication failed. Please try again."
                status.color = ORANGE
                page.update()

        form_controls = [
            ft.Container(
                content=ft.Icon(ft.Icons.ACCOUNT_BALANCE_WALLET, size=38, color="white"),
                bgcolor=BLUE, padding=16, border_radius=16
            ),
            ft.Text(APP_NAME, size=27, weight=ft.FontWeight.BOLD, color=NAVY),
            ft.Text(
                "Earn through Venture. Build through Reserve. Live and give through Expense.",
                color=MUTED, size=12, text_align=ft.TextAlign.CENTER
            ),
            ft.Container(height=4),
            ft.Text("Create your account" if show_signup else "Welcome back",
                    size=20, weight=ft.FontWeight.BOLD, color=NAVY),
            email,
            password,
        ]
        if show_signup:
            form_controls.append(confirm_password)
        form_controls.extend([
            ft.FilledButton(
                "Create account" if show_signup else "Sign in",
                on_click=submit, width=320, bgcolor=BLUE, color="white"
            ),
            ft.TextButton(
                "Already have an account? Sign in" if show_signup else "New here? Create an account",
                on_click=show_login if show_signup else show_signup
            ),
            status,
            ft.Text(
                "Private account access. Your financial records are protected by Supabase Row Level Security.",
                size=10, color=MUTED, text_align=ft.TextAlign.CENTER
            )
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

    def dashboard_view():
        summary = calculate_summary(state["transactions"], state["assets"])
        cards = ft.ResponsiveRow([
            ft.Container(metric("Venture income", money(summary["venture"]), ft.Icons.TRENDING_UP, GREEN), col={"xs":12,"sm":6}),
            ft.Container(metric("Reserve value", money(summary["reserve"]), ft.Icons.SAVINGS, BLUE), col={"xs":12,"sm":6}),
            ft.Container(metric("Expense utilized", money(summary["expense"]), ft.Icons.TRENDING_DOWN, ORANGE), col={"xs":12,"sm":6}),
            ft.Container(metric("Estimated net position", money(summary["net"]), ft.Icons.ACCOUNT_BALANCE, NAVY), col={"xs":12,"sm":6}),
        ], run_spacing=10, spacing=10)
        actions = ft.ResponsiveRow([
            ft.Container(ft.FilledButton("＋ Venture income", on_click=lambda e: add_transaction_dialog("venture"), bgcolor=BLUE, color="white", expand=True), col={"xs":6,"sm":3}),
            ft.Container(ft.OutlinedButton("− Expense", on_click=lambda e: add_transaction_dialog("expense"), expand=True), col={"xs":6,"sm":3}),
            ft.Container(ft.OutlinedButton("＋ Reserve", on_click=lambda e: add_transaction_dialog("reserve_in"), expand=True), col={"xs":6,"sm":3}),
            ft.Container(ft.OutlinedButton("Add asset", on_click=lambda e: add_asset_dialog(), expand=True), col={"xs":6,"sm":3}),
        ], spacing=8, run_spacing=8)
        recent = sorted(state["transactions"], key=lambda x: x.get("occurred_on",""), reverse=True)[:7]
        rows = []
        for item in recent:
            sign = "+" if item["kind"] == "venture" else "−" if item["kind"] == "expense" else "↔"
            color = GREEN if item["kind"] == "venture" else ORANGE if item["kind"] == "expense" else BLUE
            rows.append(ft.ListTile(
                leading=ft.CircleAvatar(content=ft.Text(sign, color="white"), bgcolor=color),
                title=ft.Text(item.get("category") or item["kind"], weight=ft.FontWeight.W_500),
                subtitle=ft.Text(f'{item.get("occurred_on","")} · {item.get("description","")}', size=11, color=MUTED),
                trailing=ft.Text(money(item["amount"]), weight=ft.FontWeight.BOLD, color=color)
            ))
        return ft.Column([
            header("Your financial overview", "A clear view of money earned, preserved, invested and utilized."),
            cards, actions,
            panel(ft.Column([ft.Text("Recent activity", size=16, weight=ft.FontWeight.BOLD, color=NAVY),
                             *(rows if rows else [ft.Text("No transactions yet. Record your first Venture income.", color=MUTED)])], spacing=4))
        ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    def venture_view():
        items = [x for x in state["transactions"] if x["kind"] == "venture"]
        total = sum(float(x["amount"]) for x in items)
        return section_list("Venture", "Money coming in from work, services and productive activities.",
                            items, f"Total recorded income: {money(total)}",
                            lambda e: add_transaction_dialog("venture"))

    def expense_view():
        items = [x for x in state["transactions"] if x["kind"] == "expense"]
        total = sum(float(x["amount"]) for x in items)
        groups = group_expenses(items)
        group_controls = [ft.ListTile(title=ft.Text(k), trailing=ft.Text(money(v), weight=ft.FontWeight.BOLD)) for k,v in groups.items()]
        return ft.Column([
            header("Expense", "Money utilized for personal, family and charity purposes."),
            metric("Total utilized", money(total), ft.Icons.RECEIPT_LONG, ORANGE),
            panel(ft.Column([ft.Text("Spending by purpose", weight=ft.FontWeight.BOLD), *(group_controls or [ft.Text("No expenses recorded.", color=MUTED)])], spacing=2)),
            transaction_list(items),
            ft.FilledButton("Record expense", icon=ft.Icons.ADD, on_click=lambda e: add_transaction_dialog("expense"), bgcolor=ORANGE)
        ], spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def reserve_view():
        assets = state["assets"]
        asset_total = sum(float(x.get("quantity",0))*float(x.get("current_price",0)) for x in assets)
        reserve_in = sum(float(x["amount"]) for x in state["transactions"] if x["kind"] == "reserve_in")
        reserve_out = sum(float(x["amount"]) for x in state["transactions"] if x["kind"] == "reserve_out")
        asset_rows = []
        for a in assets:
            value = float(a.get("quantity",0))*float(a.get("current_price",0))
            cost = float(a.get("quantity",0))*float(a.get("average_cost",0))
            pnl = value-cost
            asset_rows.append(ft.ListTile(
                leading=ft.CircleAvatar(content=ft.Text((a.get("symbol") or a["asset_name"][:1])[:3], size=10), bgcolor="#E7F0FF"),
                title=ft.Text(a["asset_name"], weight=ft.FontWeight.BOLD),
                subtitle=ft.Text(f'{a.get("quantity",0)} {a.get("symbol","")} · {a.get("asset_type","")}', size=11, color=MUTED),
                trailing=ft.Column([ft.Text(money(value), weight=ft.FontWeight.BOLD),
                                    ft.Text(("+" if pnl >= 0 else "") + money(pnl), size=11, color=GREEN if pnl >= 0 else ORANGE)], spacing=1, alignment=ft.MainAxisAlignment.CENTER)
            ))
        return ft.Column([
            header("Reserve", "Money stored, savings held and investments in crypto assets."),
            ft.ResponsiveRow([
                ft.Container(metric("Asset value", money(asset_total), ft.Icons.CURRENCY_BITCOIN, BLUE), col={"xs":12,"sm":6}),
                ft.Container(metric("Cash moved in", money(reserve_in-reserve_out), ft.Icons.SAVINGS, GREEN), col={"xs":12,"sm":6})
            ], spacing=10),
            ft.Row([ft.FilledButton("Add asset", icon=ft.Icons.ADD, on_click=lambda e: add_asset_dialog(), bgcolor=BLUE, expand=True),
                    ft.OutlinedButton("Record cash into Reserve", on_click=lambda e: add_transaction_dialog("reserve_in"), expand=True)], wrap=True),
            ft.Row([ft.OutlinedButton("Record Reserve withdrawal", on_click=lambda e: add_transaction_dialog("reserve_out"))]),
            panel(ft.Column([ft.Text("Savings & investment holdings", weight=ft.FontWeight.BOLD, size=16),
                             *(asset_rows or [ft.Text("No assets yet. Add cash savings or a crypto holding.", color=MUTED)])], spacing=3))
        ], spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def transaction_list(items):
        if not items:
            return panel(ft.Text("No records yet.", color=MUTED))
        return panel(ft.Column([
            ft.Text("Transaction history", weight=ft.FontWeight.BOLD, size=16),
            *[ft.ListTile(
                leading=ft.Icon(ft.Icons.CIRCLE, color=ORANGE if x["kind"]=="expense" else GREEN),
                title=ft.Text(x.get("category") or x["kind"]),
                subtitle=ft.Text(f'{x.get("occurred_on","")} · {x.get("description","")}', size=11),
                trailing=ft.Text(money(x["amount"]), weight=ft.FontWeight.BOLD)
            ) for x in sorted(items, key=lambda x:x.get("occurred_on",""), reverse=True)]
        ], spacing=0))

    def section_list(title, subtitle, items, total_label, add_action):
        return ft.Column([
            header(title, subtitle),
            panel(ft.Text(total_label, weight=ft.FontWeight.BOLD, color=NAVY)),
            ft.FilledButton("Record income", icon=ft.Icons.ADD, on_click=add_action, bgcolor=BLUE),
            transaction_list(items)
        ], spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def reports_view():
        summary = calculate_summary(state["transactions"], state["assets"])
        groups = group_expenses([x for x in state["transactions"] if x["kind"]=="expense"])
        return ft.Column([
            header("Reports", "Your financial position from recorded activity."),
            panel(ft.Column([
                ft.Text("Venture", color=MUTED), ft.Text(money(summary["venture"]), size=22, weight=ft.FontWeight.BOLD),
                ft.Divider(), ft.Text("Reserve assets", color=MUTED), ft.Text(money(summary["reserve"]), size=22, weight=ft.FontWeight.BOLD),
                ft.Divider(), ft.Text("Expense", color=MUTED), ft.Text(money(summary["expense"]), size=22, weight=ft.FontWeight.BOLD),
                ft.Divider(), ft.Text("Estimated net position", color=MUTED), ft.Text(money(summary["net"]), size=24, weight=ft.FontWeight.BOLD, color=BLUE)
            ], spacing=5)),
            panel(ft.Column([ft.Text("Expense allocation", weight=ft.FontWeight.BOLD),
                             *( [ft.Row([ft.Text(k, expand=True), ft.Text(money(v), weight=ft.FontWeight.BOLD)]) for k,v in groups.items()] or [ft.Text("No expense data yet.", color=MUTED)] )], spacing=8))
        ], spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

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
        content_map = {"Dashboard":dashboard_view, "Venture":venture_view, "Reserve":reserve_view,
                       "Expense":expense_view, "Reports":reports_view}
        def choose(name):
            state["section"] = name
            render()
        sidebar = ft.Container(
            content=ft.Column([
                ft.Row([ft.Icon(ft.Icons.ACCOUNT_BALANCE_WALLET, color="white", size=24),
                        ft.Text("MYWEALTH", color="white", weight=ft.FontWeight.BOLD, size=16)]),
                ft.Divider(color="#38516A"),
                *[ft.Container(
                    content=ft.Row([ft.Icon(ic, color="white" if state["section"]==name else "#AFC0D0"),
                                    ft.Text(name, color="white" if state["section"]==name else "#AFC0D0", weight=ft.FontWeight.BOLD if state["section"]==name else ft.FontWeight.NORMAL)], spacing=12),
                    padding=12, border_radius=10, bgcolor="#29435C" if state["section"]==name else None,
                    on_click=lambda e,n=name: choose(n)
                ) for name,ic in nav_items],
                ft.Container(expand=True),
                ft.Text(state["user"].get("email",""), color="#AFC0D0", size=10),
                ft.TextButton("Sign out", icon=ft.Icons.LOGOUT, on_click=lambda e: sign_out())
            ], spacing=8),
            bgcolor=NAVY, padding=16, width=205
        )
        body = ft.Container(
            content=ft.Column([
                ft.Row([ft.Text(state["section"], size=14, color=MUTED),
                        ft.IconButton(ft.Icons.REFRESH, tooltip="Refresh", on_click=lambda e: reload())],
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                content_map[state["section"]]()
            ], expand=True, spacing=10),
            padding=20, expand=True
        )
        page.add(ft.Row([sidebar, body], expand=True, spacing=0))

    def reload():
        try:
            refresh_data()
            render()
        except Exception as ex:
            snack(str(ex), True)

    def sign_out():
        try:
            db.sign_out()
        finally:
            state["user"] = None
            state["transactions"] = []
            state["assets"] = []
            auth_screen()

    if not db.ready:
        page.add(ft.Container(
            content=ft.Column([
                ft.Icon(ft.Icons.SETTINGS_SUGGEST, size=42, color=BLUE),
                ft.Text("Connect MyWealth Wallet to Supabase", size=22, weight=ft.FontWeight.BOLD),
                ft.Text("Add SUPABASE_URL and SUPABASE_ANON_KEY in Render environment variables, then run the SQL setup file in Supabase.", color=MUTED, text_align=ft.TextAlign.CENTER),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12),
            alignment=ft.Alignment.CENTER, expand=True, padding=30
        ))
        return
    auth_screen(False)

if __name__ == "__main__":
    ft.run(main)
