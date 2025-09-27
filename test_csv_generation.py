#!/usr/bin/env python3
"""
Test script to verify CSV generation logic against production MongoDB data.
This simulates the Node.js API functionality in Python for testing.
"""
import os
import csv
import io
from pymongo import MongoClient
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()
MONGODB_URI = os.getenv('MONGODB_URI')

COUNTRIES = ['US', 'UK', 'CA', 'AU', 'DE', 'FR', 'ES', 'IT', 'NL', 'SE', 'NO', 'DK', 'JP']

# Currency symbol mappings
CURRENCY_SYMBOLS = {
    'USD': '$',
    'GBP': '£',
    'CAD': 'C$',
    'AUD': 'A$',
    'EUR': '€',
    'JPY': '¥',
    'SEK': 'kr',
    'NOK': 'kr',
    'DKK': 'kr'
}

# Country to currency mappings
COUNTRY_CURRENCIES = {
    'US': 'USD',
    'UK': 'GBP',
    'CA': 'CAD',
    'AU': 'AUD',
    'DE': 'EUR',
    'FR': 'EUR',
    'ES': 'EUR',
    'IT': 'EUR',
    'NL': 'EUR',
    'SE': 'SEK',
    'NO': 'NOK',
    'DK': 'DKK',
    'JP': 'JPY'
}

def format_price(price, currency):
    """Format price with appropriate currency symbol."""
    if not price or price == 0:
        return ''

    # Ensure price is a number
    try:
        price = float(price)
    except (ValueError, TypeError):
        return ''

    symbol = CURRENCY_SYMBOLS.get(currency, currency)

    # Special formatting for JPY (no decimals)
    if currency == 'JPY':
        return f"{symbol}{int(round(price))}"

    # Special formatting for Nordic currencies (kr after amount)
    if currency in ['SEK', 'NOK', 'DKK']:
        return f"{price:.2f} {symbol}"

    return f"{symbol}{price:.2f}"

def format_trial(trial):
    """Format trial information."""
    if not trial or trial == 'null' or trial is None:
        return 'None'
    return str(trial)

def format_features(features):
    """Format features array as comma-separated string."""
    if not features or not isinstance(features, list):
        return ''
    return '; '.join(str(f) for f in features if f)

def test_csv_generation():
    """Test the CSV generation with production data."""

    if not MONGODB_URI:
        print("❌ MONGODB_URI not found in environment variables")
        return

    print("🔍 Testing CSV Generation")
    print("=" * 50)

    # Connect to MongoDB
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db
    collection = db.pricing_data_production

    # Query production data
    documents = list(collection.find({}))
    print(f"📊 Found {len(documents)} production documents")

    if not documents:
        print("❌ No production data found")
        return

    # Analyze data structure
    companies = set()
    countries = set()
    plan_counts = {}

    for doc in documents:
        website = doc.get('website')
        country = doc.get('country', '').upper()
        plans = doc.get('plans', [])

        if website:
            companies.add(website)
        if country:
            countries.add(country)
        if website:
            plan_counts[website] = plan_counts.get(website, 0) + len(plans)

    print(f"🏢 Companies: {sorted(companies)}")
    print(f"🌍 Countries: {sorted(countries)}")
    print(f"📋 Plans per company: {plan_counts}")
    print()

    # Transform data for CSV
    plan_data = {}

    for doc in documents:
        website = doc.get('website', '').lower()
        country = doc.get('country', '').upper()

        if country not in COUNTRIES:
            continue

        for plan in doc.get('plans', []):
            plan_name = plan.get('name', '')
            if not plan_name:
                continue

            plan_key = f"{website}|{plan_name}"

            if plan_key not in plan_data:
                plan_data[plan_key] = {
                    'company': website.title(),
                    'plan': plan_name,
                    'features': format_features(plan.get('features', [])),
                    'trial': format_trial(plan.get('trial')),
                    'prices': {}
                }

            expected_currency = COUNTRY_CURRENCIES.get(country)
            actual_currency = plan.get('currency', expected_currency)

            plan_data[plan_key]['prices'][country] = format_price(
                plan.get('price'), actual_currency
            )

    # Generate CSV content
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer)

    # Header
    header = ['Company', 'Plan', 'Features', 'Trial'] + COUNTRIES
    writer.writerow(header)

    # Data rows
    for plan_info in plan_data.values():
        row = [
            plan_info['company'],
            plan_info['plan'],
            plan_info['features'],
            plan_info['trial']
        ]

        # Add prices for each country
        for country in COUNTRIES:
            row.append(plan_info['prices'].get(country, ''))

        writer.writerow(row)

    csv_content = csv_buffer.getvalue()
    csv_buffer.close()

    # Save to file
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"stratdesk-pricing-test-{timestamp}.csv"

    with open(filename, 'w', newline='', encoding='utf-8') as f:
        f.write(csv_content)

    # Show results
    lines = csv_content.split('\n')
    data_rows = len(lines) - 2  # Subtract header and empty last line

    print(f"✅ CSV Generated Successfully!")
    print(f"📄 Filename: {filename}")
    print(f"📊 Total rows: {data_rows} (excluding header)")
    print(f"💰 Customer value: $100")
    print()

    # Show sample of CSV content
    print("📋 CSV Preview (first 5 rows):")
    print("-" * 60)
    for i, line in enumerate(lines[:6]):
        if line.strip():
            print(f"{i:2d}: {line}")

    # Show pricing examples
    print("\n💲 Price Formatting Examples:")
    print("-" * 30)
    sample_prices = [
        (9.99, 'USD'), (9.99, 'GBP'), (12.99, 'CAD'),
        (14.99, 'AUD'), (9.99, 'EUR'), (980, 'JPY'),
        (99.00, 'SEK'), (99.00, 'NOK'), (69.00, 'DKK')
    ]

    for price, currency in sample_prices:
        formatted = format_price(price, currency)
        print(f"  {currency}: {price} → {formatted}")

    client.close()

    return filename

if __name__ == "__main__":
    test_csv_generation()