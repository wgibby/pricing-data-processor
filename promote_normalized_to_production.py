#!/usr/bin/env python3
"""
Promote normalized high-quality data to production.
Uses quality scores and our established criteria from the preview analysis.
"""
import pymongo
from pymongo import MongoClient
import os
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables
load_dotenv()

MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    print("ERROR: MONGODB_URI environment variable not found!")
    exit(1)

class NormalizedDataPromoter:
    def __init__(self):
        self.client = MongoClient(MONGODB_URI)
        self.db = self.client.pricing_db
        self.staging_collection = self.db.pricing_data
        self.production_collection = self.db.pricing_data_production

        # Production quality criteria (updated with new services)
        self.major_services = ['YOUTUBE', 'SPOTIFY', 'AUDIBLE', 'NETFLIX', 'DISNEY PLUS', 'ZWIFT', 'OPENAI', 'FIGMA', 'ANTHROPIC']
        self.single_country_services = [
            '1PASSWORD', 'ADOBE', 'APPLE MUSIC', 'DROPBOX', 'GOOGLE WORKSPACE',
            'HEADSPACE', 'LASTPASS', 'MICROSOFT 365', 'PEACOCK', 'PELOTON',
            'SKETCH', 'STRAVA', 'TIDAL', 'TRAINERROAD'
        ]

    def get_production_candidates(self):
        """Get documents that meet production criteria."""
        candidates = []

        for doc in self.staging_collection.find({}):
            website = doc.get('website', '').upper()
            quality_score = doc.get('quality_score', 0)

            # Major services with good quality (70+)
            if website in self.major_services and quality_score >= 70:
                candidates.append(doc)
            # High-quality single country services (80+)
            elif website in self.single_country_services and quality_score >= 80:
                candidates.append(doc)

        return candidates

    def backup_current_production(self):
        """Create backup of current production data."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_collection_name = f"pricing_data_production_backup_{timestamp}"
        backup_collection = self.db[backup_collection_name]

        # Copy all current production documents
        current_docs = list(self.production_collection.find({}))
        if current_docs:
            backup_collection.insert_many(current_docs)
            print(f"📦 Backed up {len(current_docs)} documents to {backup_collection_name}")
        else:
            print("📦 No existing production data to backup")

        return backup_collection_name

    def prepare_for_production(self, doc):
        """Prepare a document for production by adding metadata."""
        prod_doc = doc.copy()

        # Add production metadata
        prod_doc['promoted_at'] = datetime.utcnow()
        prod_doc['production_version'] = '2.0'  # Updated version for normalized data
        prod_doc['promotion_source'] = 'normalized_staging'

        # Ensure critical fields exist
        if 'quality_score' not in prod_doc:
            prod_doc['quality_score'] = 0

        return prod_doc

    def promote_to_production(self, dry_run=True):
        """Promote qualified documents to production."""
        if dry_run:
            print("🧪 DRY RUN MODE - No changes will be made")
        else:
            print("⚡ LIVE MODE - Promoting to production")

        print("=" * 50)

        # Get production candidates
        candidates = self.get_production_candidates()
        print(f"📊 Found {len(candidates)} documents ready for production")

        # Group by service for summary
        service_counts = {}
        for doc in candidates:
            service = doc.get('website', '')
            service_counts[service] = service_counts.get(service, 0) + 1

        print(f"\n📋 Services to promote:")
        for service, count in sorted(service_counts.items()):
            print(f"  {service}: {count} documents")

        if not candidates:
            print("❌ No documents meet production criteria")
            return False

        if not dry_run:
            # Create backup of current production
            backup_name = self.backup_current_production()

            # Clear current production collection
            deleted_count = self.production_collection.delete_many({}).deleted_count
            print(f"🗑️  Removed {deleted_count} existing production documents")

            # Prepare and insert new production data
            production_docs = []
            for doc in candidates:
                prod_doc = self.prepare_for_production(doc)
                production_docs.append(prod_doc)

            # Insert to production
            result = self.production_collection.insert_many(production_docs)
            print(f"✅ Promoted {len(result.inserted_ids)} documents to production")

            # Verify promotion
            self.verify_promotion()

        else:
            print("\n⚠️  This was a dry run. Use promote_to_production(dry_run=False) to apply changes.")

        return True

    def verify_promotion(self):
        """Verify the promotion was successful."""
        print(f"\n🔍 VERIFYING PROMOTION:")
        print("-" * 30)

        # Count documents and services
        prod_docs = list(self.production_collection.find({}))
        total_plans = 0
        service_counts = {}
        quality_scores = []

        for doc in prod_docs:
            service = doc.get('website', '')
            quality = doc.get('quality_score', 0)
            plans = doc.get('plans', [])

            service_counts[service] = service_counts.get(service, 0) + 1
            total_plans += len(plans)
            quality_scores.append(quality)

        avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0

        print(f"📊 Production collection stats:")
        print(f"  Documents: {len(prod_docs)}")
        print(f"  Services: {len(service_counts)}")
        print(f"  Total plans: {total_plans}")
        print(f"  Average quality: {avg_quality:.1f}")

        print(f"\n📋 Services in production:")
        for service, count in sorted(service_counts.items()):
            print(f"  {service}: {count} documents")

        # Check for required services
        required_services = ['YOUTUBE', 'SPOTIFY', 'NETFLIX', 'DISNEY PLUS']
        missing_services = [s for s in required_services if s not in service_counts]

        if missing_services:
            print(f"\n⚠️  Missing expected services: {missing_services}")
        else:
            print(f"\n✅ All major services present")

        return len(prod_docs), len(service_counts), total_plans

def main():
    import sys

    promoter = NormalizedDataPromoter()

    print("🚀 NORMALIZED DATA PROMOTION TOOL")
    print("=" * 60)

    if len(sys.argv) > 1 and sys.argv[1] == "--live":
        print("⚡ LIVE MODE REQUESTED")
        confirm = input("⚠️  This will replace your production database. Type 'PROMOTE' to confirm: ")
        if confirm == 'PROMOTE':
            promoter.promote_to_production(dry_run=False)
        else:
            print("❌ Promotion cancelled")
    else:
        print("🧪 Running in DRY RUN mode")
        print("Use --live flag to actually promote to production")
        promoter.promote_to_production(dry_run=True)

if __name__ == "__main__":
    main()