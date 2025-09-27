#!/usr/bin/env python3
"""
Analyze data in staging that was not promoted to production.
Identify quality issues and improvement opportunities.
"""
import pymongo
from pymongo import MongoClient
import os
from dotenv import load_dotenv
from collections import defaultdict, Counter

# Load environment variables
load_dotenv()

MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    print("ERROR: MONGODB_URI environment variable not found!")
    exit(1)

class NonProductionAnalyzer:
    def __init__(self):
        self.client = MongoClient(MONGODB_URI)
        self.db = self.client.pricing_db
        self.staging_collection = self.db.pricing_data
        self.production_collection = self.db.pricing_data_production

        # Production criteria (same as promotion script)
        self.major_services = ['YOUTUBE', 'SPOTIFY', 'AUDIBLE', 'NETFLIX', 'DISNEY PLUS', 'ZWIFT']
        self.single_country_services = [
            '1PASSWORD', 'ADOBE', 'APPLE MUSIC', 'DROPBOX', 'GOOGLE WORKSPACE',
            'HEADSPACE', 'LASTPASS', 'MICROSOFT 365', 'PEACOCK', 'PELOTON',
            'SKETCH', 'STRAVA', 'TIDAL', 'TRAINERROAD'
        ]

    def get_non_production_data(self):
        """Get documents that were NOT promoted to production."""
        all_staging = list(self.staging_collection.find({}))
        production_ids = set(doc['_id'] for doc in self.production_collection.find({}, {'_id': 1}))

        non_production = []
        for doc in all_staging:
            if doc['_id'] not in production_ids:
                non_production.append(doc)

        return non_production

    def analyze_quality_issues(self):
        """Analyze why documents weren't promoted."""
        print("🔍 NON-PRODUCTION DATA ANALYSIS")
        print("=" * 50)

        non_prod_docs = self.get_non_production_data()
        print(f"📊 Total non-production documents: {len(non_prod_docs)}")

        # Group by service and analyze
        service_analysis = defaultdict(list)
        quality_issues = {
            'low_quality_major': [],      # Major services with quality < 70
            'low_quality_single': [],     # Single country with quality < 80
            'not_in_criteria': [],        # Services not in our promotion criteria
            'missing_quality': []         # Documents without quality scores
        }

        for doc in non_prod_docs:
            website = doc.get('website', '').upper()
            quality_score = doc.get('quality_score', None)
            country = doc.get('country', '')

            service_analysis[website].append({
                'country': country,
                'quality': quality_score,
                'doc': doc
            })

            # Categorize why not promoted
            if quality_score is None:
                quality_issues['missing_quality'].append((website, country))
            elif website in self.major_services and quality_score < 70:
                quality_issues['low_quality_major'].append((website, country, quality_score))
            elif website in self.single_country_services and quality_score < 80:
                quality_issues['low_quality_single'].append((website, country, quality_score))
            elif website not in self.major_services and website not in self.single_country_services:
                quality_issues['not_in_criteria'].append((website, country, quality_score))

        return service_analysis, quality_issues

    def show_service_breakdown(self, service_analysis):
        """Show detailed breakdown by service."""
        print(f"\n📋 SERVICE-BY-SERVICE BREAKDOWN:")
        print("-" * 40)

        for service, docs in sorted(service_analysis.items()):
            countries = [d['country'] for d in docs]
            qualities = [d['quality'] for d in docs if d['quality'] is not None]
            avg_quality = sum(qualities) / len(qualities) if qualities else 0

            print(f"\n{service} ({len(docs)} documents):")
            print(f"  Countries: {', '.join(sorted(countries))}")
            print(f"  Quality: {avg_quality:.1f} avg ({min(qualities) if qualities else 'N/A'}-{max(qualities) if qualities else 'N/A'} range)")

            # Determine why not promoted
            if service in self.major_services:
                threshold = 70
                reason = "Major service needs 70+ quality"
            elif service in self.single_country_services:
                threshold = 80
                reason = "Single country needs 80+ quality"
            else:
                threshold = "N/A"
                reason = "Not in promotion criteria yet"

            print(f"  Threshold: {threshold} | Status: {reason}")

            # Show specific quality issues
            low_quality_docs = [d for d in docs if d['quality'] and d['quality'] < (threshold if threshold != "N/A" else 100)]
            if low_quality_docs:
                print(f"  Issues: {len(low_quality_docs)} docs below threshold")
                for doc in low_quality_docs[:3]:  # Show first 3
                    print(f"    - {doc['country']}: {doc['quality']:.1f}")

    def show_quality_issue_summary(self, quality_issues):
        """Show summary of quality issues."""
        print(f"\n🚨 QUALITY ISSUE SUMMARY:")
        print("-" * 30)

        print(f"Low quality major services: {len(quality_issues['low_quality_major'])}")
        for service, country, quality in quality_issues['low_quality_major']:
            print(f"  • {service} ({country}): {quality:.1f}/100")

        print(f"\nLow quality single country: {len(quality_issues['low_quality_single'])}")
        for service, country, quality in quality_issues['low_quality_single']:
            print(f"  • {service} ({country}): {quality:.1f}/100")

        print(f"\nNot in promotion criteria: {len(quality_issues['not_in_criteria'])}")
        criteria_services = set()
        for service, country, quality in quality_issues['not_in_criteria']:
            criteria_services.add(service)
        for service in sorted(criteria_services):
            docs = [(s, c, q) for s, c, q in quality_issues['not_in_criteria'] if s == service]
            print(f"  • {service}: {len(docs)} docs, avg {sum(q for s, c, q in docs)/len(docs):.1f} quality")

        print(f"\nMissing quality scores: {len(quality_issues['missing_quality'])}")

    def identify_improvement_opportunities(self, service_analysis):
        """Identify the best opportunities for improvement."""
        print(f"\n🎯 IMPROVEMENT OPPORTUNITIES:")
        print("-" * 35)

        opportunities = []

        for service, docs in service_analysis.items():
            qualities = [d['quality'] for d in docs if d['quality'] is not None]
            if not qualities:
                continue

            avg_quality = sum(qualities) / len(qualities)
            country_count = len(docs)

            # Categorize opportunities
            if service in self.major_services:
                # Major services - focus on quality improvement
                if avg_quality >= 60:  # Close to threshold
                    effort = "LOW" if avg_quality >= 65 else "MEDIUM"
                    opportunities.append({
                        'service': service,
                        'type': 'Quality improvement',
                        'effort': effort,
                        'impact': 'HIGH',
                        'details': f"{country_count} countries, {avg_quality:.1f} avg quality (need 70+)",
                        'potential_docs': country_count
                    })

            elif service in self.single_country_services:
                # Single country - already high quality or easy fix
                if avg_quality >= 70:
                    effort = "LOW" if avg_quality >= 75 else "MEDIUM"
                    opportunities.append({
                        'service': service,
                        'type': 'Quality improvement',
                        'effort': effort,
                        'impact': 'MEDIUM',
                        'details': f"{avg_quality:.1f} quality (need 80+)",
                        'potential_docs': 1
                    })

            else:
                # Not in criteria - consider adding
                if avg_quality >= 80 and country_count >= 3:
                    opportunities.append({
                        'service': service,
                        'type': 'Add to criteria',
                        'effort': 'LOW',
                        'impact': 'MEDIUM',
                        'details': f"{country_count} countries, {avg_quality:.1f} avg quality",
                        'potential_docs': country_count
                    })

        # Sort by impact and effort
        opportunities.sort(key=lambda x: (x['impact'], x['effort'] == 'LOW'), reverse=True)

        print("🏆 TOP OPPORTUNITIES:")
        for i, opp in enumerate(opportunities[:10], 1):
            print(f"{i:2}. {opp['service']} ({opp['effort']} effort, {opp['impact']} impact)")
            print(f"    {opp['type']}: {opp['details']}")
            print(f"    Potential: +{opp['potential_docs']} documents")
            print()

        return opportunities

    def generate_action_plan(self, opportunities):
        """Generate specific action plan."""
        print(f"\n📋 RECOMMENDED ACTION PLAN:")
        print("-" * 32)

        high_impact_low_effort = [o for o in opportunities if o['effort'] == 'LOW' and o['impact'] == 'HIGH']
        medium_effort_high_impact = [o for o in opportunities if o['effort'] == 'MEDIUM' and o['impact'] == 'HIGH']

        print("🎯 PHASE 1 - Quick Wins (Low Effort, High Impact):")
        if high_impact_low_effort:
            total_docs = sum(o['potential_docs'] for o in high_impact_low_effort)
            for opp in high_impact_low_effort:
                print(f"  • Fix {opp['service']} quality issues")
            print(f"  → Potential: +{total_docs} documents")
        else:
            print("  • No quick wins identified")

        print(f"\n⚡ PHASE 2 - Medium Effort, High Impact:")
        if medium_effort_high_impact:
            total_docs = sum(o['potential_docs'] for o in medium_effort_high_impact)
            for opp in medium_effort_high_impact:
                print(f"  • {opp['service']}: {opp['details']}")
            print(f"  → Potential: +{total_docs} documents")
        else:
            print("  • Review data quality for major services")

        print(f"\n🔮 PHASE 3 - Consider Adding New Services:")
        new_services = [o for o in opportunities if o['type'] == 'Add to criteria']
        if new_services:
            total_docs = sum(o['potential_docs'] for o in new_services[:5])
            for opp in new_services[:5]:
                print(f"  • {opp['service']}: {opp['details']}")
            print(f"  → Potential: +{total_docs} documents")

def main():
    analyzer = NonProductionAnalyzer()

    # Run analysis
    service_analysis, quality_issues = analyzer.analyze_quality_issues()

    # Show detailed breakdown
    analyzer.show_service_breakdown(service_analysis)

    # Show quality issues
    analyzer.show_quality_issue_summary(quality_issues)

    # Identify opportunities
    opportunities = analyzer.identify_improvement_opportunities(service_analysis)

    # Generate action plan
    analyzer.generate_action_plan(opportunities)

    print(f"\n✅ Analysis complete!")

if __name__ == "__main__":
    main()