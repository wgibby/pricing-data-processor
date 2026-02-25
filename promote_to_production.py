#!/usr/bin/env python3
"""
Simple MVP promotion script for Stratdesk pricing data.
Promotes cleaned data from pricing_data to pricing_data_production collection.
"""
import pymongo
from pymongo import MongoClient
import re
from collections import defaultdict, Counter
import os
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables
load_dotenv()

# Get MongoDB connection string
MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    print("ERROR: MONGODB_URI environment variable not found!")
    print("Please set your MongoDB connection string in your .env file:")
    print("MONGODB_URI=mongodb+srv://username:password@cluster.mongodb.net/pricing_db")
    exit(1)

# Use existing normalization rules from clean_pricing_data.py
PLAN_NORMALIZATIONS = {
    'netflix': {
        'Standard with ads': [
            'standard with ads', 'standard with adverts', 'standard with advertising',
            'standard advertising subscription', 'basic with ads', 'basic with adverts'
        ],
        'Standard': ['standard', 'standard plan', 'standard tier'],
        'Premium': ['premium', 'premium plan', 'premium tier']
    },
    'spotify': {
        'Individual': ['individual', 'premium individual', 'personal'],
        'Family': ['family', 'premium family', 'family plan'],
        'Student': ['student', 'premium student', 'student discount']
    },
    'disney': {
        'Disney+ Basic': ['disney+ basic', 'basic', 'with ads'],
        'Disney+ Premium': ['disney+ premium', 'premium', 'no ads']
    }
    # Add more services as needed
}

class ProductionPromoter:
    def __init__(self):
        self.client = MongoClient(MONGODB_URI)
        self.db = self.client.pricing_db
        self.raw_collection = self.db.pricing_data
        self.prod_collection = self.db.pricing_data_production

    def normalize_plan_name(self, plan_name, website):
        """Normalize plan name using existing rules."""
        if not plan_name:
            return plan_name

        plan_lower = plan_name.lower().strip()
        website_lower = website.lower()

        if website_lower in PLAN_NORMALIZATIONS:
            for normalized_name, variations in PLAN_NORMALIZATIONS[website_lower].items():
                if plan_lower in [v.lower() for v in variations]:
                    return normalized_name

        # If no specific rule, do basic cleaning
        return plan_name.title().strip()

    def clean_document(self, doc):
        """Clean a single document for production."""
        cleaned_doc = doc.copy()

        # Add production metadata
        cleaned_doc['promoted_at'] = datetime.utcnow()
        cleaned_doc['production_version'] = '1.0'

        # Normalize plan names
        if 'plans' in cleaned_doc:
            for plan in cleaned_doc['plans']:
                if 'name' in plan:
                    original_name = plan['name']
                    plan['name'] = self.normalize_plan_name(original_name, doc.get('website', ''))
                    plan['original_name'] = original_name

        # Ensure required fields exist
        required_fields = ['website', 'country', 'plans', 'timestamp']
        for field in required_fields:
            if field not in cleaned_doc:
                cleaned_doc[field] = None

        return cleaned_doc

    def check_production_readiness(self, website):
        """Check if a website is ready for production promotion."""
        print(f"Checking production readiness for {website}...")

        # Get all documents for this website
        docs = list(self.raw_collection.find({"website": {"$regex": f"^{website}$", "$options": "i"}}))

        if not docs:
            return False, f"No data found for {website}"

        # Check country coverage
        countries = set()
        plan_names = set()

        for doc in docs:
            if doc.get('country'):
                countries.add(doc['country'].upper())

            # Check plan normalization
            if 'plans' in doc:
                for plan in doc['plans']:
                    if 'name' in plan and plan['name']:
                        original = plan['name']
                        normalized = self.normalize_plan_name(original, website)
                        plan_names.add((original, normalized))

        # Check requirements (special exception for NOTION with 12 countries)
        country_count = len(countries)
        min_countries_needed = 12 if website.upper() == 'NOTION' else 13
        has_enough_countries = country_count >= min_countries_needed

        print(f"  Countries found: {country_count} ({sorted(list(countries))})")
        print(f"  Plan names to normalize: {len(plan_names)}")

        if not has_enough_countries:
            return False, f"Only {country_count} countries found, need {min_countries_needed}+"

        return True, f"Ready: {country_count} countries, {len(plan_names)} plan variations"

    def promote_website_to_production(self, website):
        """Promote all data for a website to production."""
        ready, message = self.check_production_readiness(website)

        if not ready:
            print(f"❌ {website} not ready for promotion: {message}")
            return False

        print(f"✅ {website} ready for promotion: {message}")

        # Get all raw documents for this website
        raw_docs = list(self.raw_collection.find({"website": {"$regex": f"^{website}$", "$options": "i"}}))

        if not raw_docs:
            print(f"❌ No documents found for {website}")
            return False

        print(f"📊 Found {len(raw_docs)} documents to promote")

        # Remove existing production data for this website
        deleted = self.prod_collection.delete_many({"website": {"$regex": f"^{website}$", "$options": "i"}})
        if deleted.deleted_count > 0:
            print(f"🗑️  Removed {deleted.deleted_count} existing production documents")

        # Clean and insert documents
        cleaned_docs = []
        for doc in raw_docs:
            cleaned_doc = self.clean_document(doc)
            cleaned_docs.append(cleaned_doc)

        # Insert to production
        result = self.prod_collection.insert_many(cleaned_docs)
        print(f"✅ Promoted {len(result.inserted_ids)} documents to production")

        # Show summary
        self.show_promotion_summary(website)

        return True

    def show_promotion_summary(self, website):
        """Show summary of promoted data."""
        docs = list(self.prod_collection.find({"website": {"$regex": f"^{website}$", "$options": "i"}}))

        if not docs:
            return

        countries = set()
        plan_names = Counter()

        for doc in docs:
            if doc.get('country'):
                countries.add(doc['country'].upper())

            if 'plans' in doc:
                for plan in doc['plans']:
                    if 'name' in plan:
                        plan_names[plan['name']] += 1

        print(f"\n📊 PRODUCTION SUMMARY FOR {website.upper()}:")
        print(f"   Countries: {len(countries)} - {sorted(list(countries))}")
        print(f"   Plan names ({len(plan_names)} unique):")

        for plan_name, count in plan_names.most_common():
            print(f"     • {plan_name}: {count} countries")
        print()

    def list_promotion_candidates(self):
        """List all websites and their promotion readiness."""
        print("📋 PROMOTION READINESS CHECK")
        print("=" * 50)

        # Get all unique websites
        websites = self.raw_collection.distinct("website")

        ready_websites = []
        not_ready_websites = []

        for website in sorted(websites):
            ready, message = self.check_production_readiness(website)

            if ready:
                ready_websites.append((website, message))
                status = "✅ READY"
            else:
                not_ready_websites.append((website, message))
                status = "❌ NOT READY"

            print(f"{status:12} {website:15} - {message}")

        print(f"\n📊 SUMMARY:")
        print(f"   Ready for promotion: {len(ready_websites)}")
        print(f"   Not ready: {len(not_ready_websites)}")

        if ready_websites:
            print(f"\n🚀 READY TO PROMOTE:")
            for website, _ in ready_websites:
                print(f"   python promote_to_production.py --promote {website}")

        return ready_websites

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Promote pricing data to production")
    parser.add_argument("--list", action="store_true", help="List promotion candidates")
    parser.add_argument("--promote", help="Promote specific website to production")
    parser.add_argument("--check", help="Check readiness of specific website")

    args = parser.parse_args()

    promoter = ProductionPromoter()

    if args.list:
        promoter.list_promotion_candidates()

    elif args.promote:
        success = promoter.promote_website_to_production(args.promote)
        if success:
            print(f"🎉 Successfully promoted {args.promote} to production!")
        else:
            print(f"❌ Failed to promote {args.promote}")

    elif args.check:
        ready, message = promoter.check_production_readiness(args.check)
        print(f"{'✅ READY' if ready else '❌ NOT READY'}: {args.check} - {message}")

    else:
        print("Usage:")
        print("  python promote_to_production.py --list")
        print("  python promote_to_production.py --check netflix")
        print("  python promote_to_production.py --promote netflix")

if __name__ == "__main__":
    main()