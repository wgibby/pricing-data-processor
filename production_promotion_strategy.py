#!/usr/bin/env python3
"""
Production promotion strategy for normalized pricing data.
Identifies which data meets quality standards for CSV product.
"""
import pymongo
from pymongo import MongoClient
import os
from dotenv import load_dotenv
from collections import defaultdict, Counter
import json
from datetime import datetime

# Load environment variables
load_dotenv()

# Get MongoDB connection string
MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    print("ERROR: MONGODB_URI environment variable not found!")
    exit(1)

class ProductionPromotionAnalyzer:
    def __init__(self):
        self.client = MongoClient(MONGODB_URI)
        self.db = self.client.pricing_db
        self.staging_collection = self.db.pricing_data
        self.production_collection = self.db.pricing_data_production

        # Production quality thresholds
        self.quality_thresholds = {
            'minimum_quality_score': 70,  # Must have 70+ quality score
            'minimum_countries': 3,       # Must have 3+ countries for major services
            'required_plan_completeness': 0.8,  # 80% of plans must be complete
            'major_services': {
                'YOUTUBE', 'SPOTIFY', 'NETFLIX', 'DISNEY PLUS', 'AUDIBLE',
                'ANTHROPIC', 'OPENAI', 'FIGMA'
            }
        }

    def analyze_service_readiness(self):
        """Analyze which services are ready for production promotion."""
        print("🎯 PRODUCTION READINESS ANALYSIS")
        print("=" * 50)

        # Get all documents (assuming they're normalized)
        documents = list(self.staging_collection.find({}))

        # Group by service
        services = defaultdict(list)
        for doc in documents:
            service = doc.get('website', '').upper()
            services[service].append(doc)

        ready_for_production = []
        needs_improvement = []
        single_country_services = []

        print("\n📊 SERVICE ANALYSIS:")
        print("-" * 30)

        for service, docs in sorted(services.items()):
            country_count = len(docs)
            quality_scores = [doc.get('quality_score', 0) for doc in docs if 'quality_score' in doc]
            avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0

            # Calculate completeness
            total_plans = 0
            complete_plans = 0
            for doc in docs:
                plans = doc.get('plans', [])
                total_plans += len(plans)
                for plan in plans:
                    if (plan.get('name') and plan.get('price') and
                        plan.get('currency') and plan.get('name') != 'N/A'):
                        complete_plans += 1

            completeness = complete_plans / total_plans if total_plans > 0 else 0

            # Determine readiness
            is_major_service = service in self.quality_thresholds['major_services']
            min_countries = self.quality_thresholds['minimum_countries'] if is_major_service else 1

            meets_quality = avg_quality >= self.quality_thresholds['minimum_quality_score']
            meets_coverage = country_count >= min_countries
            meets_completeness = completeness >= self.quality_thresholds['required_plan_completeness']

            status = "🟢 READY" if (meets_quality and meets_coverage and meets_completeness) else "🟡 NEEDS WORK"

            if country_count == 1 and not is_major_service:
                status = "🟠 SINGLE COUNTRY"
                single_country_services.append((service, docs[0]))

            print(f"\n{service}:")
            print(f"  Countries: {country_count} | Quality: {avg_quality:.1f} | Completeness: {completeness:.1%}")
            print(f"  Status: {status}")

            if status == "🟢 READY":
                ready_for_production.extend(docs)
            elif status == "🟡 NEEDS WORK":
                needs_improvement.append((service, docs, {
                    'quality_issue': not meets_quality,
                    'coverage_issue': not meets_coverage,
                    'completeness_issue': not meets_completeness
                }))

        # Summary
        print(f"\n📈 PROMOTION SUMMARY:")
        print("-" * 25)
        print(f"✅ Ready for production: {len(ready_for_production)} documents")
        print(f"⚠️  Need improvement: {len([item[1] for item in needs_improvement])} documents")
        print(f"🟠 Single country (review): {len(single_country_services)} services")

        return ready_for_production, needs_improvement, single_country_services

    def generate_promotion_plan(self):
        """Generate specific promotion plan."""
        ready, needs_work, single_country = self.analyze_service_readiness()

        print(f"\n🚀 PRODUCTION PROMOTION PLAN")
        print("=" * 40)

        # Services ready for immediate promotion
        ready_services = defaultdict(list)
        for doc in ready:
            service = doc.get('website', '')
            ready_services[service].append(doc.get('country', ''))

        print("\n1️⃣ IMMEDIATE PROMOTION (High Quality):")
        print("-" * 35)
        for service, countries in sorted(ready_services.items()):
            print(f"  ✅ {service}: {len(countries)} countries - {', '.join(sorted(countries))}")

        # Services needing work
        print("\n2️⃣ NEEDS IMPROVEMENT:")
        print("-" * 25)
        for service, docs, issues in needs_work:
            countries = [doc.get('country', '') for doc in docs]
            issue_list = []
            if issues['quality_issue']:
                issue_list.append("quality")
            if issues['coverage_issue']:
                issue_list.append("coverage")
            if issues['completeness_issue']:
                issue_list.append("completeness")

            print(f"  ⚠️  {service}: {len(countries)} countries - Issues: {', '.join(issue_list)}")

        # Single country services for review
        print("\n3️⃣ SINGLE COUNTRY SERVICES (Review for inclusion):")
        print("-" * 45)
        for service, doc in single_country:
            quality = doc.get('quality_score', 0)
            country = doc.get('country', '')
            status = "✅ Include" if quality >= 80 else "❌ Skip"
            print(f"  {status} {service} ({country}): Quality {quality:.1f}")

        # Calculate potential CSV expansion
        current_production = self.production_collection.count_documents({})
        potential_new = len(ready) + len([s for s, d in single_country if d.get('quality_score', 0) >= 80])

        print(f"\n📊 CSV PRODUCT EXPANSION:")
        print("-" * 30)
        print(f"Current production docs: {current_production}")
        print(f"Ready for promotion: {len(ready)}")
        print(f"High-quality single country: {len([s for s, d in single_country if d.get('quality_score', 0) >= 80])}")
        print(f"Potential total: {current_production + potential_new}")
        print(f"Expansion: +{(potential_new/current_production)*100:.1f}%")

        return ready, single_country

    def create_promotion_candidates_report(self):
        """Create detailed report of promotion candidates."""
        ready, single_country = self.generate_promotion_plan()

        # High-quality single country services to include
        quality_single = [(s, d) for s, d in single_country if d.get('quality_score', 0) >= 80]

        all_candidates = ready + [doc for _, doc in quality_single]

        print(f"\n📋 DETAILED PROMOTION CANDIDATES:")
        print("=" * 40)
        print(f"Total documents ready: {len(all_candidates)}")

        # Group by service for final review
        service_summary = defaultdict(list)
        for doc in all_candidates:
            service = doc.get('website', '')
            country = doc.get('country', '')
            quality = doc.get('quality_score', 0)
            service_summary[service].append((country, quality))

        for service, data in sorted(service_summary.items()):
            countries = [item[0] for item in data]
            avg_quality = sum(item[1] for item in data) / len(data)
            print(f"\n{service} ({len(countries)} countries, avg quality: {avg_quality:.1f}):")
            for country, quality in sorted(data):
                print(f"  - {country}: {quality:.1f}")

        return all_candidates

def main():
    analyzer = ProductionPromotionAnalyzer()

    print("🎯 PRODUCTION PROMOTION ANALYZER")
    print("=" * 60)

    # Run analysis
    candidates = analyzer.create_promotion_candidates_report()

    print(f"\n✅ Analysis complete!")
    print(f"📊 {len(candidates)} documents are ready for production promotion")
    print(f"\n💡 Next steps:")
    print("  1. Review the promotion candidates above")
    print("  2. Run normalization script if not already done")
    print("  3. Use promote_to_production.py to move ready data")

if __name__ == "__main__":
    main()