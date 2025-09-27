#!/usr/bin/env python3
"""
Detailed preview of normalization changes before applying to live database.
Shows exact before/after comparisons for key documents.
"""
import sys
sys.path.append('.')
from normalize_pricing_data import PricingDataNormalizer
import pymongo
from pymongo import MongoClient
import os
from dotenv import load_dotenv
import json

# Load environment variables
load_dotenv()

MONGODB_URI = os.getenv('MONGODB_URI')

def show_detailed_preview():
    """Show detailed before/after preview for key documents."""
    normalizer = PricingDataNormalizer()
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db
    collection = db.pricing_data

    print("🔍 DETAILED NORMALIZATION PREVIEW")
    print("=" * 60)
    print("This shows EXACT before/after changes for key documents")
    print("=" * 60)

    # Key services to examine
    key_examples = [
        {'website': 'youtube premium', 'country': 'us'},  # Service consolidation
        {'website': 'disney+', 'country': 'us'},          # Plan explosion fix
        {'website': 'spotify', 'country': 'us'},          # Billing period extraction
        {'website': 'youtube', 'country': 'us'},          # Complex plan names
        {'website': 'audible', 'country': 'us'},          # Plan standardization
    ]

    for i, query in enumerate(key_examples, 1):
        doc = collection.find_one(query)
        if not doc:
            print(f"\n❌ Document not found: {query}")
            continue

        print(f"\n{'='*20} EXAMPLE {i} {'='*20}")
        print(f"🎯 TARGET: {doc.get('website')} - {doc.get('country')}")
        print("-" * 60)

        # Show original document structure
        print("\n📝 BEFORE NORMALIZATION:")
        print("-" * 25)
        print(f"Website: {doc.get('website')}")
        print(f"Country: {doc.get('country')}")
        print(f"Plans ({len(doc.get('plans', []))}):")

        for j, plan in enumerate(doc.get('plans', [])[:8], 1):  # Show first 8 plans
            name = plan.get('name', 'N/A')
            price = plan.get('price', 'N/A')
            currency = plan.get('currency', 'N/A')
            print(f"  {j}. {name}")
            print(f"     Price: {price} {currency}")

        if len(doc.get('plans', [])) > 8:
            print(f"     ... and {len(doc.get('plans', [])) - 8} more plans")

        # Apply normalization
        normalized = normalizer.normalize_document(doc)

        # Show normalized document
        print("\n✨ AFTER NORMALIZATION:")
        print("-" * 24)
        print(f"Website: {normalized.get('website')}")
        print(f"Country: {normalized.get('country')}")
        print(f"Quality Score: {normalized.get('quality_score', 0):.1f}/100")
        print(f"Plans ({len(normalized.get('plans', []))}):")

        for j, plan in enumerate(normalized.get('plans', [])[:8], 1):
            name = plan.get('name', 'N/A')
            price = plan.get('price', 'N/A')
            currency = plan.get('currency', 'N/A')
            billing = plan.get('billing_period', '')
            billing_text = f" [{billing}]" if billing else ""
            print(f"  {j}. {name}{billing_text}")
            print(f"     Price: {price} {currency}")

        if len(normalized.get('plans', [])) > 8:
            print(f"     ... and {len(normalized.get('plans', [])) - 8} more plans")

        # Show specific changes made
        changes = normalized['_normalization']['changes_made']
        print(f"\n🔄 CHANGES SUMMARY:")
        print("-" * 18)
        print(f"Website changed: {changes['website_changed']}")
        print(f"Plans normalized: {changes['plans_normalized']}")
        print(f"Billing periods extracted: {changes['billing_periods_extracted']}")

        # Show specific plan changes
        if changes['plans_normalized'] > 0 or changes['billing_periods_extracted'] > 0:
            print(f"\n📋 DETAILED PLAN CHANGES:")
            print("-" * 26)

            original_plans = doc.get('plans', [])
            normalized_plans = normalized.get('plans', [])

            for k, (orig, norm) in enumerate(zip(original_plans, normalized_plans), 1):
                orig_name = orig.get('name', '')
                norm_name = norm.get('name', '')
                billing = norm.get('billing_period', '')

                if orig_name != norm_name or billing:
                    print(f"  Plan {k}:")
                    print(f"    Before: '{orig_name}'")
                    print(f"    After:  '{norm_name}'{f' + billing_period: {billing}' if billing else ''}")

        print("\n" + "="*60)

    print(f"\n✅ PREVIEW COMPLETE")
    print("This shows exactly what will change when normalization is applied.")
    print("No data has been modified - this is just a preview.")

def show_impact_summary():
    """Show overall impact summary."""
    normalizer = PricingDataNormalizer()
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db
    collection = db.pricing_data

    print(f"\n📊 OVERALL IMPACT SUMMARY")
    print("=" * 30)

    total_docs = collection.count_documents({})
    total_changes = 0
    service_changes = 0
    plan_changes = 0
    billing_extractions = 0
    quality_scores = []

    print("Analyzing all documents...")

    for doc in collection.find({}):
        normalized = normalizer.normalize_document(doc)
        changes = normalized['_normalization']['changes_made']

        if changes['website_changed']:
            service_changes += 1
        if changes['plans_normalized'] > 0:
            plan_changes += 1
        if changes['billing_periods_extracted'] > 0:
            billing_extractions += 1

        quality_scores.append(normalized.get('quality_score', 0))

        if (changes['website_changed'] or changes['plans_normalized'] > 0 or
            changes['billing_periods_extracted'] > 0):
            total_changes += 1

    avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0
    high_quality = len([s for s in quality_scores if s >= 70])

    print(f"\nTotal documents: {total_docs}")
    print(f"Documents with changes: {total_changes} ({(total_changes/total_docs)*100:.1f}%)")
    print(f"Service name changes: {service_changes}")
    print(f"Documents with plan changes: {plan_changes}")
    print(f"Documents with billing extractions: {billing_extractions}")
    print(f"Average quality score: {avg_quality:.1f}/100")
    print(f"High quality docs (70+): {high_quality} ({(high_quality/total_docs)*100:.1f}%)")

if __name__ == "__main__":
    show_detailed_preview()
    show_impact_summary()