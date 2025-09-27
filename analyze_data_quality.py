#!/usr/bin/env python3
"""
Analyze data quality issues in pricing_data collection for normalization.
Identifies duplicate services, plan name explosion, and billing period confusion.
"""
import pymongo
from pymongo import MongoClient
import os
from dotenv import load_dotenv
from collections import defaultdict, Counter
import json

# Load environment variables
load_dotenv()

# Get MongoDB connection string
MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    print("ERROR: MONGODB_URI environment variable not found!")
    exit(1)

def analyze_data_quality():
    """Analyze quality issues in pricing_data collection."""
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db
    collection = db.pricing_data

    print("🔍 PRICING DATA QUALITY ANALYSIS")
    print("=" * 60)

    # Get all documents
    documents = list(collection.find({}))
    print(f"📊 Total documents: {len(documents)}")

    # 1. Analyze services (website field)
    print("\n1️⃣ SERVICE ANALYSIS")
    print("-" * 30)
    services = Counter()
    service_countries = defaultdict(set)

    for doc in documents:
        website = doc.get('website', '').upper()
        country = doc.get('country', '').upper()
        services[website] += 1
        service_countries[website].add(country)

    print(f"Unique services: {len(services)}")
    for service, count in services.most_common():
        countries_list = sorted(service_countries[service])
        print(f"  {service}: {count} docs, {len(countries_list)} countries ({', '.join(countries_list)})")

    # 2. Identify potential duplicate services
    print("\n2️⃣ POTENTIAL DUPLICATE SERVICES")
    print("-" * 35)

    # Look for similar service names
    service_names = list(services.keys())
    potential_duplicates = []

    for i, service1 in enumerate(service_names):
        for j, service2 in enumerate(service_names[i+1:], i+1):
            # Check if one service name is contained in another
            if service1 in service2 or service2 in service1:
                potential_duplicates.append((service1, service2))
            # Check for common patterns
            elif any(word in service1 and word in service2 for word in ['YOUTUBE', 'DISNEY', 'NETFLIX', 'SPOTIFY']):
                if service1 != service2:  # Different names but same base service
                    potential_duplicates.append((service1, service2))

    for dup1, dup2 in potential_duplicates:
        print(f"  🔄 {dup1} vs {dup2}")
        print(f"     Countries: {sorted(service_countries[dup1])} vs {sorted(service_countries[dup2])}")

    # 3. Analyze plan name explosion
    print("\n3️⃣ PLAN NAME ANALYSIS")
    print("-" * 25)

    service_plan_counts = defaultdict(set)
    all_plan_names = []

    for doc in documents:
        website = doc.get('website', '').upper()
        plans = doc.get('plans', [])

        for plan in plans:
            plan_name = plan.get('name', '').strip()
            if plan_name:
                service_plan_counts[website].add(plan_name)
                all_plan_names.append(plan_name)

    # Show services with many plan variations
    for service, plan_names in sorted(service_plan_counts.items(), key=lambda x: len(x[1]), reverse=True):
        plan_count = len(plan_names)
        if plan_count > 5:  # Show services with many plans
            print(f"  {service}: {plan_count} unique plan names")
            sorted_plans = sorted(plan_names)
            for plan in sorted_plans[:10]:  # Show first 10
                print(f"    - {plan}")
            if plan_count > 10:
                print(f"    ... and {plan_count - 10} more")
            print()

    # 4. Analyze billing period confusion
    print("\n4️⃣ BILLING PERIOD CONFUSION")
    print("-" * 32)

    billing_indicators = ['annual', 'monthly', 'yearly', 'month', 'year', '(annual)', '(monthly)']
    plans_with_billing_in_name = []

    for plan_name in all_plan_names:
        plan_lower = plan_name.lower()
        if any(indicator in plan_lower for indicator in billing_indicators):
            plans_with_billing_in_name.append(plan_name)

    print(f"Plans with billing period in name: {len(plans_with_billing_in_name)}")

    # Group by base name
    billing_groups = defaultdict(list)
    for plan in plans_with_billing_in_name:
        # Try to extract base name
        base = plan
        for indicator in billing_indicators:
            base = base.replace(f"({indicator.title()})", "").replace(f" {indicator.title()}", "").replace(indicator, "").strip()
        billing_groups[base].append(plan)

    for base, variations in sorted(billing_groups.items()):
        if len(variations) > 1:
            print(f"  Base: {base}")
            for var in sorted(variations):
                print(f"    - {var}")
            print()

    # 5. Country coverage analysis
    print("\n5️⃣ COUNTRY COVERAGE")
    print("-" * 20)

    all_countries = set()
    for doc in documents:
        country = doc.get('country', '').upper()
        if country:
            all_countries.add(country)

    print(f"Total countries covered: {len(all_countries)}")
    print(f"Countries: {', '.join(sorted(all_countries))}")

    # Show which services need more country coverage
    print("\nServices needing more country coverage:")
    target_countries = {'US', 'CA', 'UK', 'AU', 'DE', 'FR', 'ES', 'IT', 'NL', 'BR', 'MX', 'JP', 'IN'}

    for service in sorted(services.keys()):
        covered = service_countries[service]
        missing = target_countries - covered
        if missing:
            print(f"  {service}: Missing {len(missing)} countries - {', '.join(sorted(missing))}")

if __name__ == "__main__":
    analyze_data_quality()