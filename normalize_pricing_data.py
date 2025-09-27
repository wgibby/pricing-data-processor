#!/usr/bin/env python3
"""
Data normalization script for pricing_data collection.
Handles service consolidation, plan name normalization, and billing period extraction.
"""
import pymongo
from pymongo import MongoClient
import os
from dotenv import load_dotenv
import re
from collections import defaultdict
import json
from datetime import datetime

# Load environment variables
load_dotenv()

# Get MongoDB connection string
MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    print("ERROR: MONGODB_URI environment variable not found!")
    exit(1)

class PricingDataNormalizer:
    def __init__(self):
        self.client = MongoClient(MONGODB_URI)
        self.db = self.client.pricing_db
        self.collection = self.db.pricing_data

        # Service consolidation mapping
        self.service_mapping = {
            'YOUTUBE PREMIUM': 'YOUTUBE',
            'MICROSOFT365': 'MICROSOFT 365',
            'DISNEY+': 'DISNEY PLUS',  # Standardize naming
        }

        # Plan name normalization patterns
        self.plan_normalizations = {
            # Disney+ plan standardization
            'DISNEY PLUS': {
                'Disney+ Basic': 'Basic',
                'Disney+ Basic (Extra Member)': 'Basic',
                'Disney+ Premium': 'Premium',
                'Disney+ Premium (Extra Member)': 'Premium',
                'Disney+ Premium - Add-on': 'Premium',
                'Disney+ Premium Extra User': 'Premium',
                'Disney+ Add-on Member': 'Premium',
                'Disney+ Annual Plan': 'Standard',
                'Disney+ Monthly Plan': 'Standard',
                'Disney+ Extra User': 'Premium',
                'Disney Bundle': 'Bundle',
                'Disney Bundle Trio Basic': 'Bundle Basic',
                'Disney Bundle Trio Premium': 'Bundle Premium',
                'Disney+ (No Ads)': 'Premium',
                'Disney+ (With Ads)': 'Basic',
            },

            # YouTube plan standardization
            'YOUTUBE': {
                'Premium Individual': 'Individual',
                'Premium Family': 'Family',
                'Premium Lite': 'Lite',
                'Individual (Annual)': 'Individual',
                'Individual Annual': 'Individual',
                'Individual Monthly': 'Individual',
                'Family Monthly': 'Family',
                'Music Premium': 'Music',
                'YouTube Music': 'Music',
                'YouTube Premium': 'Individual',
            },

            # Audible plan standardization - preserve credit information
            'AUDIBLE': {
                'Audible Membership': 'Plus',
                'Audible Premium': 'Premium Plus',
                'Audible Premium Plus': 'Premium Plus',
                'Premium Plus (Monthly)': 'Premium Plus',
                'Premium Plus Annual': 'Premium Plus',
                'Premium Plus Annual 24 credits': 'Premium Plus 24 Credits',  # Preserve credits
                'Audible Subscription': 'Plus',
                'Audible Trial Subscription': 'Plus',
                'Audible Prime Trial Subscription': 'Plus',
            },

            # Spotify plan standardization - keep Audiobooks Access as distinct plan
            'SPOTIFY': {
                'Premium Standard': 'Individual',
                # 'Audiobooks Access': 'Individual',  # Removed - keep as distinct plan
            }
        }

        # Billing period extraction patterns
        self.billing_patterns = [
            (r'\(annual\)', 'annual'),
            (r'\(monthly\)', 'monthly'),
            (r'\(yearly\)', 'annual'),
            (r' annual$', 'annual'),
            (r' monthly$', 'monthly'),
            (r' yearly$', 'annual'),
            (r'^annual ', 'annual'),
            (r'^monthly ', 'monthly'),
        ]

        # Quality scoring weights
        self.quality_weights = {
            'has_plans': 30,
            'has_pricing': 25,
            'has_currency': 15,
            'plan_completeness': 20,
            'data_consistency': 10
        }

    def normalize_service_name(self, website):
        """Normalize service names using consolidation mapping."""
        website_upper = website.upper()
        return self.service_mapping.get(website_upper, website_upper)

    def extract_billing_period(self, plan_name):
        """Extract billing period from plan name and return cleaned name + period."""
        plan_lower = plan_name.lower()
        extracted_period = None
        cleaned_name = plan_name

        for pattern, period in self.billing_patterns:
            if re.search(pattern, plan_lower):
                extracted_period = period
                cleaned_name = re.sub(pattern, '', plan_name, flags=re.IGNORECASE).strip()
                break

        return cleaned_name, extracted_period

    def normalize_plan_name(self, service, plan_name):
        """Normalize plan name using service-specific rules."""
        # First extract billing period
        clean_name, billing_period = self.extract_billing_period(plan_name)

        # Then apply service-specific normalization
        if service in self.plan_normalizations:
            normalized = self.plan_normalizations[service].get(clean_name, clean_name)
        else:
            normalized = clean_name

        return normalized, billing_period

    def calculate_quality_score(self, document):
        """Calculate quality score for a document (0-100)."""
        score = 0
        plans = document.get('plans', [])

        # Has plans (30 points)
        if plans:
            score += self.quality_weights['has_plans']

        if not plans:
            return score

        # Analyze plan quality
        valid_plans = 0
        total_plans = len(plans)

        for plan in plans:
            plan_score = 0

            # Has pricing (25 points)
            price = plan.get('price')
            if price and price != 'N/A' and price != '':
                plan_score += self.quality_weights['has_pricing']

            # Has currency (15 points)
            currency = plan.get('currency')
            if currency and currency != 'N/A' and currency != '':
                plan_score += self.quality_weights['has_currency']

            # Plan completeness (20 points)
            name = plan.get('name', '').strip()
            if name and name != 'N/A':
                plan_score += self.quality_weights['plan_completeness']

            if plan_score >= 50:  # Threshold for valid plan
                valid_plans += 1

        # Data consistency (10 points)
        if total_plans > 0 and (valid_plans / total_plans) >= 0.7:
            score += self.quality_weights['data_consistency']

        # Add weighted plan scores
        if total_plans > 0:
            plan_contribution = (valid_plans / total_plans) * 60  # 60 points max from plans
            score += plan_contribution

        return min(100, score)

    def normalize_document(self, doc):
        """Normalize a single document."""
        normalized_doc = doc.copy()

        # Normalize service name
        original_website = doc.get('website', '')
        normalized_website = self.normalize_service_name(original_website)
        normalized_doc['website'] = normalized_website

        # Normalize plans
        plans = doc.get('plans', [])
        normalized_plans = []

        for plan in plans:
            normalized_plan = plan.copy()
            original_name = plan.get('name', '')

            if original_name:
                # Normalize plan name and extract billing period
                norm_name, billing_period = self.normalize_plan_name(normalized_website, original_name)
                normalized_plan['name'] = norm_name

                # Add billing period if extracted
                if billing_period:
                    normalized_plan['billing_period'] = billing_period

            normalized_plans.append(normalized_plan)

        normalized_doc['plans'] = normalized_plans

        # Calculate quality score
        quality_score = self.calculate_quality_score(normalized_doc)
        normalized_doc['quality_score'] = quality_score

        # Add normalization metadata
        normalized_doc['_normalization'] = {
            'normalized_at': datetime.utcnow(),
            'original_website': original_website,
            'changes_made': {
                'website_changed': original_website != normalized_website,
                'plans_normalized': len([p for p in plans if p.get('name') != normalized_plans[plans.index(p)].get('name')]),
                'billing_periods_extracted': len([p for p in normalized_plans if 'billing_period' in p])
            }
        }

        return normalized_doc

    def preview_normalizations(self, limit=10):
        """Preview what normalizations would be applied."""
        print("🔍 NORMALIZATION PREVIEW")
        print("=" * 50)

        documents = list(self.collection.find({}).limit(limit))

        for i, doc in enumerate(documents, 1):
            print(f"\n📄 Document {i}: {doc.get('website')} - {doc.get('country')}")
            print("-" * 30)

            normalized = self.normalize_document(doc)
            changes = normalized['_normalization']['changes_made']

            # Show service changes
            if changes['website_changed']:
                print(f"🏢 Service: {doc.get('website')} → {normalized.get('website')}")

            # Show plan changes
            if changes['plans_normalized'] > 0:
                print(f"📋 Plan changes: {changes['plans_normalized']} plans normalized")

                original_plans = doc.get('plans', [])
                normalized_plans = normalized.get('plans', [])

                for j, (orig, norm) in enumerate(zip(original_plans, normalized_plans)):
                    orig_name = orig.get('name', '')
                    norm_name = norm.get('name', '')
                    billing = norm.get('billing_period', '')

                    if orig_name != norm_name or billing:
                        print(f"  Plan {j+1}: {orig_name}")
                        print(f"    → {norm_name}{f' ({billing})' if billing else ''}")

            print(f"📊 Quality Score: {normalized.get('quality_score', 0):.1f}/100")

        print(f"\n✅ Preview complete. Showing {len(documents)} of {self.collection.count_documents({})} documents.")

    def apply_normalizations(self, dry_run=True):
        """Apply normalizations to all documents."""
        if dry_run:
            print("🧪 DRY RUN MODE - No changes will be saved")
        else:
            print("⚡ LIVE MODE - Changes will be saved to database")

        print("=" * 50)

        total_docs = self.collection.count_documents({})
        processed = 0
        updated = 0

        for doc in self.collection.find({}):
            processed += 1

            if processed % 10 == 0:
                print(f"📊 Processed {processed}/{total_docs} documents...")

            normalized = self.normalize_document(doc)

            # Check if document actually changed
            changes = normalized['_normalization']['changes_made']
            has_changes = (changes['website_changed'] or
                          changes['plans_normalized'] > 0 or
                          changes['billing_periods_extracted'] > 0)

            if has_changes:
                updated += 1

                if not dry_run:
                    # Update document in database
                    self.collection.replace_one(
                        {'_id': doc['_id']},
                        normalized
                    )

        print(f"\n✅ Processing complete!")
        print(f"📊 Total documents: {total_docs}")
        print(f"🔄 Documents updated: {updated}")
        print(f"📈 Update rate: {(updated/total_docs)*100:.1f}%")

        if dry_run:
            print("\n⚠️  This was a dry run. Use apply_normalizations(dry_run=False) to save changes.")

def main():
    normalizer = PricingDataNormalizer()

    print("🚀 PRICING DATA NORMALIZATION TOOL")
    print("=" * 60)

    while True:
        print("\nOptions:")
        print("1. Preview normalizations (10 documents)")
        print("2. Preview normalizations (all documents)")
        print("3. Apply normalizations (dry run)")
        print("4. Apply normalizations (LIVE - saves to database)")
        print("5. Exit")

        choice = input("\nSelect option (1-5): ").strip()

        if choice == '1':
            normalizer.preview_normalizations(10)
        elif choice == '2':
            normalizer.preview_normalizations(1000)
        elif choice == '3':
            normalizer.apply_normalizations(dry_run=True)
        elif choice == '4':
            confirm = input("⚠️  This will modify your database. Type 'CONFIRM' to proceed: ")
            if confirm == 'CONFIRM':
                normalizer.apply_normalizations(dry_run=False)
            else:
                print("❌ Operation cancelled.")
        elif choice == '5':
            break
        else:
            print("❌ Invalid option. Please select 1-5.")

if __name__ == "__main__":
    main()