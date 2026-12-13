# MyWealth Wallet

A private personal finance wallet built with Flet + Python + Supabase, designed around three sections:

- **Venture** — money earned from work, projects, teaching, services and other income.
- **Reserve** — cash savings and investment assets, including manually tracked crypto holdings.
- **Expense** — money used for personal, family and charitable purposes.

## Technology

- Flet 1.1.4
- Python
- Supabase Auth + PostgreSQL
- Render
- GitHub

## Important accounting model

- Venture income is recorded as income.
- Moving money into or out of Reserve is tracked as a reserve movement, not an ordinary expense.
- Crypto holdings are recorded as assets with quantity, current estimated price and average purchase price.
- Expense categories are Personal, Family and Charity.
- Crypto prices are entered manually in this initial version; there is no live exchange-price feed or trading integration.

## 1. Create the Supabase tables

1. Open the Supabase project you want to use.
2. Open **SQL Editor**.
3. Open `sql/setup.sql` from this repository.
4. Run the complete SQL script.
5. In Supabase Authentication settings, choose whether to require email confirmation. For a private wallet, use a strong password and keep account creation restricted after your owner account is created.

The tables are named `wealth_transactions` and `wealth_assets`. They do not replace or modify tables belonging to other applications.

## 2. Configure environment variables

Set these in Render:

- `SUPABASE_URL` — your Supabase project URL.
- `SUPABASE_ANON_KEY` — your Supabase publishable/anon key (never use the service-role key in the app).
- `PRIMARY_CURRENCY` — `NGN`.

Do not commit secrets to GitHub.

## 3. Run locally

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
# Set SUPABASE_URL and SUPABASE_ANON_KEY in your environment first.
flet run --web --port 8550 main.py
```

## 4. Deploy to Render

1. Push this project to a GitHub repository.
2. In Render, select **New > Web Service** and connect the repository.
3. Runtime: Python.
4. Build command: `pip install -r requirements.txt`
5. Start command: `python main.py`
6. Add the three environment variables listed above.
7. Deploy.

`render.yaml` is included as a Blueprint reference.

## Security notes

- Supabase Row Level Security policies restrict rows to the authenticated user.
- Use the Supabase anon/publishable key only; never expose the service-role key.
- Use a unique, strong password and secure your email account.
- This is a personal recordkeeping wallet, not a bank account, exchange, payment processor or custody wallet.
- No crypto is bought, sold, transferred or stored by this application. Crypto balances and prices are manually entered for tracking.
- Export/backup and additional account recovery features should be added before relying on this for sole recordkeeping.

## Current scope

The starter app supports sign-up/sign-in, recording Venture income, Expense, Reserve cash movements, adding savings/crypto assets, and basic reports. Editing/deleting records, recurring entries, automatic price feeds, exports, budgets and advanced charts are future enhancements.


## Authentication troubleshooting

- The sign-up screen is a separate screen. Use **New here? Create an account** to open it.
- Sign-up requires a valid email and a password of at least 8 characters; the confirmation field must match.
- If Supabase email confirmation is enabled, create the account, open the verification email, confirm it, then return to the app and sign in.
- In Supabase, check **Authentication > Users** to confirm that the account was created.
- In Render, confirm `SUPABASE_URL` and `SUPABASE_ANON_KEY` are set correctly, then redeploy.
- Use the Supabase publishable/anon key only. Do not use the service-role key.
- The app now displays Supabase authentication errors on the sign-in/sign-up screen instead of silently failing.


## Sign-in screen mode fix

This release fixes a screen-mode variable naming bug that could cause the app to keep displaying the sign-up form even after selecting the sign-in link. Replace the previous project files with this ZIP and redeploy.
