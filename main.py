import inspect
import io
import os
import secrets
import tempfile
import time
import traceback
import flet as ft
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from config import APP_NAME, PRIMARY_CURRENCY
from database import Database
from finance import money, calculate_summary, group_expenses
from logo import logo, show_startup, prepare_assets

NAVY = "#10243A"
BLUE = "#2563EB"
GREEN = "#16845B"
ORANGE = "#C46A32"
BG = "#F4F7FB"
MUTED = "#718096"


HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(tempfile.gettempdir(), "mywealth_assets")   # built at start-up by logo.prepare_assets()
STATEMENT_DIR = os.path.join(ASSETS_DIR, "statements")
KIND_LABELS = {"venture": "Venture income", "expense": "Expense", "reserve_in": "Moved to Reserve",
               "reserve_out": "Withdrawn from Reserve"}


def pdf_money(value):
    return f"NGN {float(value):,.2f}"


def build_statement_pdf(year, month, email, transactions, assets):
    """Builds a structured one-month statement and returns the PDF as bytes."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

    start = f"{year:04d}-{month:02d}-01"
    nxt = f"{year + (month == 12):04d}-{(month % 12) + 1:02d}-01"
    day = lambda t: str(t.get("occurred_on", ""))[:10]
    prior = [t for t in transactions if day(t) < start]
    month_tx = sorted([t for t in transactions if start <= day(t) < nxt], key=day)
    through = [t for t in transactions if day(t) < nxt]

    opening = calculate_summary(prior, [])
    activity = calculate_summary(month_tx, [])
    closing = calculate_summary(through, assets)
    expenses = group_expenses([t for t in month_tx if t["kind"] == "expense"])
    month_name = datetime(year, month, 1).strftime("%B %Y")

    navy, blue, grey, line = colors.HexColor("#10243A"), colors.HexColor("#2563EB"), colors.HexColor("#718096"), colors.HexColor("#E2E8F0")
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, textColor=navy, spaceBefore=14, spaceAfter=6)
    small = ParagraphStyle("small", fontName="Helvetica", fontSize=8, textColor=grey, leading=11)
    cell = ParagraphStyle("cell", fontName="Helvetica", fontSize=8.5, leading=11)

    def table(rows, widths, header=True, right_cols=(), bold_last=False):
        t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
        style = [("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 5),
                 ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LINEBELOW", (0, 0), (-1, -1), 0.4, line)]
        if header:
            style += [("BACKGROUND", (0, 0), (-1, 0), navy), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                      ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
        for c in right_cols:
            style.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
        if bold_last:
            style += [("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F1F5F9"))]
        t.setStyle(TableStyle(style))
        return t

    def page_frame(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(grey)
        canvas.drawString(18 * mm, 10 * mm, "MyWealth monthly statement - generated from recorded activity. Not a bank statement.")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    story = []
    banner = Table([[Paragraph('<font color="white" size="18"><b>MyWealth</b></font>', cell),
                     Paragraph(f'<para align="right"><font color="white" size="11"><b>Monthly Statement</b></font><br/>'
                               f'<font color="#CBD5E1" size="9">{month_name}</font></para>', cell)]],
                   colWidths=[85 * mm, 89 * mm])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), navy), ("TOPPADDING", (0, 0), (-1, -1), 12),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 12), ("LEFTPADDING", (0, 0), (-1, -1), 12),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 12), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story += [banner, Spacer(1, 8)]
    story.append(Paragraph(f"Account: <b>{email}</b> &nbsp;&nbsp;|&nbsp;&nbsp; Period: 1 {month_name.split()[0]} to "
                           f"end of {month_name} &nbsp;&nbsp;|&nbsp;&nbsp; Generated: {date.today():%d %b %Y}", small))

    # Summary
    story.append(Paragraph("Statement summary", h2))
    rows = [["Item", "Amount"],
            ["Opening available balance", pdf_money(opening["available"])],
            ["+ Venture income", pdf_money(activity["venture"])],
            ["- Expenses", pdf_money(activity["expense"])],
            ["- Moved into Reserve", pdf_money(sum(float(t["amount"]) for t in month_tx if t["kind"] == "reserve_in"))],
            ["+ Withdrawn from Reserve", pdf_money(sum(float(t["amount"]) for t in month_tx if t["kind"] == "reserve_out"))],
            ["Closing available balance", pdf_money(closing["available"])]]
    story.append(table(rows, [120 * mm, 54 * mm], right_cols=(1,), bold_last=True))
    story.append(Spacer(1, 6))
    rows = [["Position at month end", "Amount"],
            ["Available balance", pdf_money(closing["available"])],
            ["Reserve value (cash moved in + assets)", pdf_money(closing["reserve"])],
            ["Estimated net position", pdf_money(closing["net"])]]
    story.append(table(rows, [120 * mm, 54 * mm], right_cols=(1,), bold_last=True))
    story.append(Paragraph("Asset holdings are valued at their latest recorded prices, not month-end prices.", small))

    # Expense allocation
    story.append(Paragraph("Expense allocation", h2))
    if expenses:
        total = sum(expenses.values()) or 1
        rows = [["Category", "Share", "Amount"]] + [[k, f"{v / total:.0%}", pdf_money(v)] for k, v in
                                                       sorted(expenses.items(), key=lambda kv: -kv[1])]
        rows.append(["Total", "100%", pdf_money(sum(expenses.values()))])
        story.append(table(rows, [100 * mm, 20 * mm, 54 * mm], right_cols=(1, 2), bold_last=True))
    else:
        story.append(Paragraph("No expenses recorded this month.", small))

    # Reserve holdings
    if assets:
        story.append(Paragraph("Reserve holdings", h2))
        rows = [["Asset", "Type", "Quantity", "Price", "Value"]]
        for a in assets:
            q, p = float(a.get("quantity", 0)), float(a.get("current_price", 0))
            rows.append([a.get("asset_name", ""), a.get("asset_type", ""), f"{q:,.6g}", pdf_money(p), pdf_money(q * p)])
        story.append(table(rows, [50 * mm, 32 * mm, 28 * mm, 32 * mm, 32 * mm], right_cols=(2, 3, 4)))

    # Transactions
    story.append(Paragraph("Transactions", h2))
    if month_tx:
        rows = [["Date", "Type", "Category", "Description", "Amount"]]
        for t in month_tx:
            sign = "+" if t["kind"] in ("venture", "reserve_out") else "-"
            rows.append([day(t), KIND_LABELS.get(t["kind"], t["kind"]), Paragraph(str(t.get("category", "")), cell),
                         Paragraph(str(t.get("description") or ""), cell), f"{sign}{pdf_money(t['amount'])}"])
        story.append(table(rows, [22 * mm, 40 * mm, 27 * mm, 45 * mm, 40 * mm], right_cols=(4,)))
        story.append(Paragraph("Moves into or out of Reserve change Available balance and Reserve value equally, so they do not change net position.", small))
    else:
        story.append(Paragraph("No transactions recorded this month.", small))

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm,
                      bottomMargin=18 * mm, title=f"MyWealth statement {month_name}", author="MyWealth"
                      ).build(story, onFirstPage=page_frame, onLaterPages=page_frame)
    return buffer.getvalue()


def main(page: ft.Page):
    page.title = APP_NAME
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = BG
    page.padding = 0
    page.window_min_width = 360
    page.window_min_height = 640

    show_startup(page, BG)      # boot screen, then splash screen (see logo.py)

    db = Database()
    state = {"user": None, "section": "Dashboard", "transactions": [], "assets": []}

    def snack(message, error=False):
        page.show_dialog(ft.SnackBar(ft.Text(message), bgcolor="#B42318" if error else "#176B4D"))

    def refresh_data():
        state["transactions"] = db.list_transactions()
        state["assets"] = db.list_assets()

    def header(title, subtitle=""):
        return ft.Column([
            ft.Text(title, size=25, weight=ft.FontWeight.BOLD, color=NAVY),
            ft.Text(subtitle, size=12, color=MUTED) if subtitle else ft.Container(height=2)
        ], spacing=3)

    def metric(title, value, icon, color, col=None):
        return ft.Container(
            content=ft.Column([
                ft.Container(ft.Icon(icon, color=color, size=20), bgcolor=f"{color}18", padding=8, border_radius=10),
                ft.Text(title, size=11, color=MUTED, max_lines=2),
                ft.Text(value, size=16, weight=ft.FontWeight.BOLD, color=NAVY, no_wrap=True),
            ], spacing=6, tight=True),
            bgcolor="white", padding=12, border_radius=16,
            border=ft.Border.all(1, "#E8EDF4"), col=col
        )

    def panel(content, padding=16):
        return ft.Container(content=content, bgcolor="white", padding=padding, border_radius=16,
                            border=ft.Border.all(1, "#E8EDF4"))

    def add_transaction_dialog(kind):
        title_map = {
            "venture": "Record Venture income",
            "expense": "Record Expense",
            "reserve_in": "Move money into Reserve",
            "reserve_out": "Withdraw from Reserve",
        }
        amount = ft.TextField(label=f"Amount ({PRIMARY_CURRENCY})", keyboard_type=ft.KeyboardType.NUMBER)
        category = ft.Dropdown(label="Category", options=[
            ft.DropdownOption(x) for x in (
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
        asset_type = ft.Dropdown(label="Asset type", value="Crypto", options=[ft.DropdownOption("Crypto"), ft.DropdownOption("Cash savings"), ft.DropdownOption("Other investment")])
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

    def auth_screen():
        email = ft.TextField(label="Email", keyboard_type=ft.KeyboardType.EMAIL)
        password = ft.TextField(label="Password", password=True, can_reveal_password=True)
        mode = {"signup": False}
        status = ft.Text("Sign in to your private finance wallet.", color=MUTED, size=12)
        def submit(e):
            try:
                if mode["signup"]:
                    result = db.sign_up(email.value.strip(), password.value)
                    if result:
                        status.value = "Account created. If email confirmation is enabled, confirm your email then sign in."
                        mode["signup"] = False
                        toggle.text = "Create account"
                    else:
                        status.value = "Account created. Sign in when ready."
                else:
                    user = db.sign_in(email.value.strip(), password.value)
                    state["user"] = user
                    refresh_data()
                    render()
                    page.update()
                    return
                page.update()
            except Exception as ex:
                status.value = str(ex)
                page.update()
        def toggle_mode(e):
            mode["signup"] = not mode["signup"]
            toggle.text = "Back to sign in" if mode["signup"] else "Create account"
            submit_btn.text = "Create account" if mode["signup"] else "Sign in"
            status.value = "Create your private account." if mode["signup"] else "Sign in to your private finance wallet."
            page.update()
        toggle = ft.TextButton("Create account", on_click=toggle_mode)
        submit_btn = ft.FilledButton("Sign in", on_click=submit, width=300)
        page.controls.clear()
        page.add(ft.Container(
            content=ft.Column([
                ft.Container(ft.Icon(ft.Icons.ACCOUNT_BALANCE_WALLET, size=42, color="white"),
                             bgcolor=BLUE, padding=18, border_radius=18),
                ft.Text(APP_NAME, size=28, weight=ft.FontWeight.BOLD, color=NAVY),
                ft.Text("Earn through Venture. Build through Reserve. Live and give through Expense.", color=MUTED, size=12),
                ft.Container(height=10), email, password, submit_btn, toggle, status,
                ft.Text("Your records are private to your signed-in account.", size=10, color=MUTED)
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=14, width=340),
            alignment=ft.Alignment.CENTER, expand=True, padding=24
        ))
        page.update()

    def dashboard_view():
        summary = calculate_summary(state["transactions"], state["assets"])
        cards = ft.ResponsiveRow([
            metric("Venture income", money(summary["venture"]), ft.Icons.TRENDING_UP, GREEN, col={"xs":6,"sm":3}),
            metric("Expense utilized", money(summary["expense"]), ft.Icons.TRENDING_DOWN, ORANGE, col={"xs":6,"sm":3}),
            metric("Available balance", money(summary["available"]), ft.Icons.ACCOUNT_BALANCE_WALLET, GREEN, col={"xs":6,"sm":3}),
            metric("Reserve value", money(summary["reserve"]), ft.Icons.SAVINGS, BLUE, col={"xs":6,"sm":3}),
            metric("Estimated net position", money(summary["net"]), ft.Icons.ACCOUNT_BALANCE, NAVY, col={"xs":12,"sm":12}),
        ], run_spacing=10, spacing=10)
        actions = ft.ResponsiveRow([
            ft.Container(ft.FilledButton("＋ Venture income", on_click=lambda e: add_transaction_dialog("venture"), style=ft.ButtonStyle(bgcolor=BLUE, color="white"), expand=True), col={"xs":6,"sm":3}),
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
            ft.ResponsiveRow([metric("Total utilized", money(total), ft.Icons.RECEIPT_LONG, ORANGE, col=12)]),
            panel(ft.Column([ft.Text("Spending by purpose", weight=ft.FontWeight.BOLD), *(group_controls or [ft.Text("No expenses recorded.", color=MUTED)])], spacing=2)),
            transaction_list(items),
            ft.FilledButton("Record expense", icon=ft.Icons.ADD, on_click=lambda e: add_transaction_dialog("expense"), style=ft.ButtonStyle(bgcolor=ORANGE, color="white"))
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
                metric("Asset value", money(asset_total), ft.Icons.CURRENCY_BITCOIN, BLUE, col={"xs":6,"sm":3}),
                metric("Cash moved in", money(reserve_in-reserve_out), ft.Icons.SAVINGS, GREEN, col={"xs":6,"sm":3})
            ], spacing=10),
            ft.ResponsiveRow([
                ft.Container(ft.FilledButton("Add asset", icon=ft.Icons.ADD, on_click=lambda e: add_asset_dialog(),
                                             style=ft.ButtonStyle(bgcolor=BLUE, color="white")), col={"xs":12,"sm":4}),
                ft.Container(ft.OutlinedButton("Cash into Reserve", on_click=lambda e: add_transaction_dialog("reserve_in")),
                             col={"xs":6,"sm":4}),
                ft.Container(ft.OutlinedButton("Withdraw", on_click=lambda e: add_transaction_dialog("reserve_out")),
                             col={"xs":6,"sm":4}),
            ], spacing=8, run_spacing=8),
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
            ft.FilledButton("Record income", icon=ft.Icons.ADD, on_click=add_action, style=ft.ButtonStyle(bgcolor=BLUE, color="white")),
            transaction_list(items)
        ], spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def reports_view():
        summary = calculate_summary(state["transactions"], state["assets"])
        groups = group_expenses([x for x in state["transactions"] if x["kind"]=="expense"])
        today = date.today()
        months = []
        y, m = today.year, today.month
        for _ in range(12):
            months.append((y, m))
            y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        month_pick = ft.Dropdown(label="Statement month", value=f"{months[0][0]}-{months[0][1]:02d}",
                                 options=[ft.DropdownOption(f"{yy}-{mm:02d}", datetime(yy, mm, 1).strftime("%B %Y"))
                                          for yy, mm in months])

        async def print_statement(e):
            try:
                yy, mm = [int(x) for x in month_pick.value.split("-")]
                data = build_statement_pdf(yy, mm, state["user"].get("email", ""), state["transactions"], state["assets"])
                os.makedirs(STATEMENT_DIR, exist_ok=True)
                for old_name in os.listdir(STATEMENT_DIR):          # keep the folder tidy
                    path = os.path.join(STATEMENT_DIR, old_name)
                    if time.time() - os.path.getmtime(path) > 900:
                        os.remove(path)
                name = f"{secrets.token_urlsafe(24)}.pdf"             # unguessable link
                with open(os.path.join(STATEMENT_DIR, name), "wb") as fh:
                    fh.write(data)
                result = page.launch_url(f"/statements/{name}")
                if inspect.isawaitable(result):
                    await result
                snack("Statement ready. If it did not open, allow pop-ups and tap again.")
            except Exception as ex:
                print(traceback.format_exc(), flush=True)
                snack(f"Could not create statement: {ex}", True)

        return ft.Column([
            header("Reports", "Your financial position from recorded activity."),
            panel(ft.Column([
                ft.Text("Monthly statement", weight=ft.FontWeight.BOLD),
                ft.Text("A structured PDF of one month: summary, expenses, holdings and every transaction.",
                        size=12, color=MUTED),
                month_pick,
                ft.FilledButton("Print monthly statement (PDF)", icon=ft.Icons.PICTURE_AS_PDF, on_click=print_statement,
                                style=ft.ButtonStyle(bgcolor=BLUE, color="white")),
            ], spacing=10)),
            panel(ft.Column([
                ft.Text("Venture", color=MUTED), ft.Text(money(summary["venture"]), size=22, weight=ft.FontWeight.BOLD),
                ft.Divider(), ft.Text("Available balance", color=MUTED), ft.Text(money(summary["available"]), size=22, weight=ft.FontWeight.BOLD),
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
        try:
            _render()
        except Exception:
            err = traceback.format_exc()
            print(err, flush=True)
            page.controls.clear()
            page.add(ft.Container(
                content=ft.Column([ft.Text("Dashboard error", size=20, weight=ft.FontWeight.BOLD),
                                   ft.Text(err, selectable=True, size=12)],
                                  scroll=ft.ScrollMode.AUTO),
                padding=20, expand=True))
            page.update()

    def _render():
        page.controls.clear()
        sections = [
            ("Dashboard", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD),
            ("Venture", ft.Icons.WORK_OUTLINE, ft.Icons.WORK),
            ("Reserve", ft.Icons.SAVINGS_OUTLINED, ft.Icons.SAVINGS),
            ("Expense", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG),
            ("Reports", ft.Icons.QUERY_STATS, ft.Icons.QUERY_STATS),
        ]
        content_map = {"Dashboard": dashboard_view, "Venture": venture_view, "Reserve": reserve_view,
                       "Expense": expense_view, "Reports": reports_view}
        names = [x[0] for x in sections]

        def choose(e):
            state["section"] = names[e.control.selected_index]
            render()

        def show_notifications(e):
            recent = sorted(state["transactions"], key=lambda x: x.get("occurred_on", ""), reverse=True)[:5]
            labels = {"venture": "Venture income", "expense": "Expense", "reserve_in": "Moved into Reserve",
                      "reserve_out": "Withdrawn from Reserve"}
            rows = [ft.ListTile(
                leading=ft.Icon(ft.Icons.NOTIFICATIONS_NONE, color=BLUE),
                title=ft.Text(f'{labels.get(x["kind"], x["kind"])}: {money(x["amount"])}', size=13),
                subtitle=ft.Text(f'{x.get("occurred_on", "")} · {x.get("category", "")}', size=11, color=MUTED),
            ) for x in recent]
            page.show_dialog(ft.AlertDialog(
                title=ft.Text("Notifications"),
                content=ft.Column(rows or [ft.Text("You're all caught up. Recent activity will appear here.", color=MUTED)],
                                  tight=True, width=320, scroll=ft.ScrollMode.AUTO),
                actions=[ft.TextButton("Close", on_click=lambda e: page.pop_dialog())],
            ))

        def change_password_dialog(e=None):
            new_pw = ft.TextField(label="New password", password=True, can_reveal_password=True)
            confirm = ft.TextField(label="Confirm new password", password=True, can_reveal_password=True)
            msg = ft.Text("", size=12, color="#B42318")
            def save(e):
                try:
                    if new_pw.value != confirm.value:
                        raise ValueError("The two passwords do not match.")
                    db.change_password(new_pw.value)
                    page.pop_dialog()
                    snack("Password updated.")
                except Exception as ex:
                    msg.value = str(ex)
                    page.update()
            page.pop_dialog()
            page.show_dialog(ft.AlertDialog(
                modal=True, title=ft.Text("Change password"),
                content=ft.Column([new_pw, confirm, msg], tight=True, width=300),
                actions=[ft.TextButton("Cancel", on_click=lambda e: page.pop_dialog()),
                         ft.FilledButton("Update", on_click=save)],
            ))

        def about_dialog(e=None):
            page.pop_dialog()
            page.show_dialog(ft.AlertDialog(
                title=ft.Text("About MyWealth"),
                content=ft.Text("Venture is money earned, Reserve is money kept and invested, and Expense is money "
                                "used for Personal, Family and Charity purposes. Crypto prices are entered manually.",
                                size=13),
                actions=[ft.TextButton("Close", on_click=lambda e: page.pop_dialog())],
            ))

        def show_profile(e):
            email = state["user"].get("email", "")
            page.show_dialog(ft.AlertDialog(
                title=ft.Text("Profile"),
                content=ft.Column([
                    ft.Container(ft.Icon(ft.Icons.PERSON, color="white", size=36), bgcolor=BLUE, padding=16,
                                 border_radius=40),
                    ft.Text(email, size=14, weight=ft.FontWeight.BOLD, color=NAVY),
                    ft.Divider(),
                    ft.ListTile(leading=ft.Icon(ft.Icons.LOCK_OUTLINE), title=ft.Text("Change password", size=13),
                                on_click=change_password_dialog),
                    ft.ListTile(leading=ft.Icon(ft.Icons.PAYMENTS_OUTLINED), title=ft.Text("Currency", size=13),
                                trailing=ft.Text(PRIMARY_CURRENCY, size=12, color=MUTED)),
                    ft.ListTile(leading=ft.Icon(ft.Icons.INFO_OUTLINE), title=ft.Text("About MyWealth", size=13),
                                on_click=about_dialog),
                    ft.Text("Your records are private to your signed-in account.", size=11, color=MUTED,
                            text_align=ft.TextAlign.CENTER),
                ], tight=True, width=320, scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
                actions=[ft.TextButton("Close", on_click=lambda e: page.pop_dialog()),
                         ft.FilledButton("Sign out", icon=ft.Icons.LOGOUT,
                                         on_click=lambda e: (page.pop_dialog(), sign_out()))],
            ))

        top_bar = ft.Container(
            content=ft.Row([
                ft.Row([
                    logo(36),
                    ft.Text("MyWealth", color="white", weight=ft.FontWeight.BOLD, size=17),
                ], spacing=8),
                ft.Row([
                    ft.IconButton(ft.Icons.NOTIFICATIONS_OUTLINED, icon_color="white", tooltip="Notifications",
                                  on_click=show_notifications),
                    ft.IconButton(ft.Icons.ACCOUNT_CIRCLE_OUTLINED, icon_color="white", tooltip="Profile",
                                  on_click=show_profile),
                    ft.IconButton(ft.Icons.REFRESH, icon_color="white", tooltip="Refresh",
                                  on_click=lambda e: reload()),
                ], spacing=0),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=NAVY, padding=ft.Padding(left=14, top=6, right=4, bottom=6),
        )

        nav = ft.NavigationBar(
            selected_index=names.index(state["section"]),
            on_change=choose,
            bgcolor="white",
            destinations=[ft.NavigationBarDestination(icon=ic, selected_icon=sel, label=name)
                          for name, ic, sel in sections],
        )

        body = ft.Container(content=content_map[state["section"]](), padding=ft.Padding(left=14, top=14, right=14, bottom=6), expand=True)
        page.add(ft.Column([top_bar, body, nav], expand=True, spacing=0))
        page.update()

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
    auth_screen()

if __name__ == "__main__":
    prepare_assets(ASSETS_DIR, os.path.join(HERE, "assets"))   # boot logo, favicon, icons (own PNGs in ./assets win)
    os.makedirs(STATEMENT_DIR, exist_ok=True)
    ft.run(main, assets_dir=ASSETS_DIR)
