#!/usr/bin/env python3
"""
Generate preview CSV from normalized data ready for production.
Shows exactly what the expanded CSV product would look like.
"""
import pymongo
from pymongo import MongoClient
import os
from dotenv import load_dotenv
import csv
from datetime import datetime
import json

# Load environment variables
load_dotenv()

MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    print("ERROR: MONGODB_URI environment variable not found!")
    exit(1)

def get_production_ready_data():
    """Get documents that are ready for production promotion."""
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db
    collection = db.pricing_data

    # Criteria for production readiness (based on our analysis)
    production_ready = []

    # Major services with multi-country coverage (quality 70+, 3+ countries)
    major_services = ['YOUTUBE', 'SPOTIFY', 'AUDIBLE', 'NETFLIX', 'DISNEY PLUS', 'ZWIFT']

    # High-quality single country services (quality 80+)
    single_country_services = [
        '1PASSWORD', 'ADOBE', 'APPLE MUSIC', 'DROPBOX', 'GOOGLE WORKSPACE',
        'HEADSPACE', 'LASTPASS', 'MICROSOFT 365', 'PEACOCK', 'PELOTON',
        'SKETCH', 'STRAVA', 'TIDAL', 'TRAINERROAD'
    ]

    for doc in collection.find({}):
        website = doc.get('website', '').upper()
        quality_score = doc.get('quality_score', 0)

        # Include major services with good quality
        if website in major_services and quality_score >= 70:
            production_ready.append(doc)
        # Include high-quality single country services
        elif website in single_country_services and quality_score >= 80:
            production_ready.append(doc)

    return production_ready

def generate_preview_csv():
    """Generate preview CSV with normalized data."""
    production_ready = get_production_ready_data()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"pricing_preview_normalized_{timestamp}.csv"

    print(f"🔍 GENERATING PREVIEW CSV")
    print("=" * 40)
    print(f"📊 Documents to include: {len(production_ready)}")

    # Count by service
    service_counts = {}
    for doc in production_ready:
        service = doc.get('website', '')
        service_counts[service] = service_counts.get(service, 0) + 1

    print(f"📋 Services included:")
    for service, count in sorted(service_counts.items()):
        print(f"  {service}: {count} countries")

    # Generate CSV
    with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = [
            'service', 'country', 'plan_name', 'price', 'currency',
            'billing_period', 'features', 'quality_score', 'extraction_date',
            'plan_url', 'notes'
        ]

        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()

        total_plans = 0

        for doc in production_ready:
            website = doc.get('website', '')
            country = doc.get('country', '')
            quality_score = doc.get('quality_score', 0)
            timestamp = doc.get('timestamp', '')

            plans = doc.get('plans', [])

            for plan in plans:
                plan_name = plan.get('name', '')
                price = plan.get('price', '')
                currency = plan.get('currency', '')
                features = plan.get('features', [])
                billing_period = plan.get('billing_period', 'monthly')  # New normalized field

                # Clean and format features
                if isinstance(features, list):
                    features_str = '; '.join([f for f in features if f and f != 'N/A'])
                else:
                    features_str = str(features) if features else ''

                # Skip empty or invalid plans
                if not plan_name or plan_name == 'N/A' or not price or price == 'N/A':
                    continue

                writer.writerow({
                    'service': website,
                    'country': country.upper(),
                    'plan_name': plan_name,
                    'price': price,
                    'currency': currency,
                    'billing_period': billing_period,
                    'features': features_str,
                    'quality_score': f"{quality_score:.1f}",
                    'extraction_date': timestamp,
                    'plan_url': '',  # Could add if needed
                    'notes': f"Normalized data"
                })

                total_plans += 1

        print(f"\n✅ CSV generated: {filename}")
        print(f"📊 Total plans: {total_plans}")
        print(f"📈 Average plans per service: {total_plans/len(service_counts):.1f}")

        return filename, total_plans, service_counts

def compare_with_current_production():
    """Compare preview with current production collection."""
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db
    production_collection = db.pricing_data_production

    # Get current production stats
    current_docs = list(production_collection.find({}))
    current_plans = sum(len(doc.get('plans', [])) for doc in current_docs)
    current_services = set(doc.get('website', '').upper() for doc in current_docs)

    # Get preview stats
    preview_data = get_production_ready_data()
    preview_plans = sum(len(doc.get('plans', [])) for doc in preview_data)
    preview_services = set(doc.get('website', '').upper() for doc in preview_data)

    print(f"\n📊 COMPARISON WITH CURRENT PRODUCTION:")
    print("=" * 45)
    print(f"Current production:")
    print(f"  Documents: {len(current_docs)}")
    print(f"  Plans: {current_plans}")
    print(f"  Services: {len(current_services)}")

    print(f"\nNormalized preview:")
    print(f"  Documents: {len(preview_data)}")
    print(f"  Plans: {preview_plans}")
    print(f"  Services: {len(preview_services)}")

    print(f"\nExpansion:")
    print(f"  +{len(preview_data) - len(current_docs)} documents ({((len(preview_data) - len(current_docs))/len(current_docs))*100:.1f}%)")
    print(f"  +{preview_plans - current_plans} plans ({((preview_plans - current_plans)/current_plans)*100:.1f}%)")
    print(f"  +{len(preview_services - current_services)} new services")

    # Show new services
    new_services = preview_services - current_services
    if new_services:
        print(f"\nNew services in preview:")
        for service in sorted(new_services):
            print(f"  + {service}")

def generate_comparison_report():
    """Generate detailed comparison report."""
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db

    # Current production data
    production_docs = list(db.pricing_data_production.find({}))

    # Preview data
    preview_docs = get_production_ready_data()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_filename = f"preview_comparison_report_{timestamp}.txt"

    with open(report_filename, 'w') as f:
        f.write("PRICING DATA EXPANSION PREVIEW REPORT\n")
        f.write("=" * 50 + "\n\n")

        f.write(f"Report generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        # Service-by-service comparison
        f.write("SERVICE-BY-SERVICE COMPARISON:\n")
        f.write("-" * 30 + "\n")

        # Get all services
        all_services = set()
        for doc in production_docs + preview_docs:
            all_services.add(doc.get('website', '').upper())

        for service in sorted(all_services):
            prod_docs = [d for d in production_docs if d.get('website', '').upper() == service]
            prev_docs = [d for d in preview_docs if d.get('website', '').upper() == service]

            prod_countries = {d.get('country', '') for d in prod_docs}
            prev_countries = {d.get('country', '') for d in prev_docs}

            f.write(f"\n{service}:\n")
            f.write(f"  Current: {len(prod_docs)} documents ({', '.join(sorted(prod_countries)) if prod_countries else 'none'})\n")
            f.write(f"  Preview: {len(prev_docs)} documents ({', '.join(sorted(prev_countries)) if prev_countries else 'none'})\n")

            if prev_docs and not prod_docs:
                f.write(f"  Status: NEW SERVICE\n")
            elif len(prev_docs) > len(prod_docs):
                f.write(f"  Status: EXPANSION (+{len(prev_docs) - len(prod_docs)} countries)\n")
            elif len(prev_docs) == len(prod_docs):
                f.write(f"  Status: SAME\n")

        f.write(f"\nREPORT COMPLETE\n")

    print(f"\n📄 Detailed report saved: {report_filename}")
    return report_filename

def main():
    print("🔍 PRICING DATA PREVIEW GENERATOR")
    print("=" * 50)

    # Generate preview CSV
    csv_filename, total_plans, service_counts = generate_preview_csv()

    # Compare with current production
    compare_with_current_production()

    # Generate detailed report
    report_filename = generate_comparison_report()

    print(f"\n✅ PREVIEW COMPLETE!")
    print("=" * 25)
    print(f"📄 Preview CSV: {csv_filename}")
    print(f"📄 Comparison report: {report_filename}")
    print(f"\nYou can now review the exact data that would be promoted to production.")
    print(f"No changes have been made to your production database.")

if __name__ == "__main__":
    main()