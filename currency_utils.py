"""Currency configuration shared by exports and printable documents."""

from __future__ import annotations


# Most common currencies for small lending businesses, grouped by region.
# Keep this list in sync with SUPPORTED_CURRENCIES in web/components.js.
SUPPORTED_CURRENCIES = {
    # Asia-Pacific
    "PHP", "SGD", "HKD", "CNY", "TWD", "JPY", "KRW", "INR", "PKR", "BDT",
    "LKR", "NPR", "THB", "MYR", "IDR", "VND", "AUD", "NZD",
    # Europe
    "EUR", "CHF", "GBP", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "RON",
    "TRY", "UAH",
    # Americas
    "USD", "CAD", "MXN", "BRL", "ARS", "CLP", "COP", "PEN",
    # Middle East & Africa
    "AED", "SAR", "QAR", "KWD", "BHD", "OMR", "JOD", "ILS", "EGP", "MAD",
    "ZAR", "NGN", "KES", "GHS", "XOF", "XAF",
}
# Currencies normally shown without minor units.
ZERO_DECIMAL_CURRENCIES = {"JPY", "KRW", "VND", "IDR", "CLP", "XOF", "XAF", "HUF", "TWD"}
# Currencies with three minor-unit digits (ISO 4217).
THREE_DECIMAL_CURRENCIES = {"KWD", "BHD", "OMR", "JOD"}


def normalize_currency(code) -> str:
    normalized = str(code or "PHP").strip().upper()
    return normalized if normalized in SUPPORTED_CURRENCIES else "PHP"


def currency_decimals(currency_code) -> int:
    code = normalize_currency(currency_code)
    if code in ZERO_DECIMAL_CURRENCIES:
        return 0
    if code in THREE_DECIMAL_CURRENCIES:
        return 3
    return 2


def currency_from_connection(connection) -> str:
    row = connection.execute(
        "SELECT value FROM settings WHERE key = 'currency'"
    ).fetchone()
    value = row[0] if row else "PHP"
    return normalize_currency(value)


def format_money(amount, currency_code: str) -> str:
    code = normalize_currency(currency_code)
    decimals = currency_decimals(code)
    return f"{code} {float(amount or 0):,.{decimals}f}"
