#!/usr/bin/env python3
"""
Analyze country coverage gaps in raw dataset.
Identify services that need more countries for complete coverage.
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

class CountryCoverageAnalyzer:
    def __init__(self):
        self.client = MongoClient(MONGODB_URI)
        self.db = self.client.pricing_db
        self.staging_collection = self.db.pricing_data

        # Target countries for complete coverage
        self.target_countries = {
            'US', 'UK', 'CA', 'AU', 'DE', 'FR', 'ES', 'IT', 'NL', 'BR', 'MX', 'JP', 'IN'
        }

        # Services already in production (complete coverage)
        self.production_services = {
            'YOUTUBE', 'SPOTIFY', 'AUDIBLE', 'NETFLIX', 'DISNEY PLUS', 'OPENAI',
            'ANTHROPIC', 'FIGMA', '1PASSWORD', 'ADOBE', 'APPLE MUSIC', 'DROPBOX',
            'GOOGLE WORKSPACE', 'HEADSPACE', 'LASTPASS', 'MICROSOFT 365', 'PEACOCK',
            'PELOTON', 'SKETCH', 'STRAVA', 'TIDAL', 'TRAINERROAD', 'ZWIFT'
        }

    def analyze_country_coverage(self):
        """Analyze country coverage for all services."""
        print("🌍 COUNTRY COVERAGE ANALYSIS")
        print("=" * 50)

        # Get all documents
        all_docs = list(self.staging_collection.find({}))

        # Group by service
        service_coverage = defaultdict(set)
        service_quality = defaultdict(list)

        for doc in all_docs:
            website = doc.get('website', '').upper()
            country = doc.get('country', '').upper()
            quality = doc.get('quality_score', 0)

            if country:
                service_coverage[website].add(country)
                service_quality[website].append(quality)

        return service_coverage, service_quality

    def categorize_services(self, service_coverage, service_quality):
        """Categorize services by coverage level."""
        coverage_tiers = {
            'complete': [],      # 10+ countries or in production
            'strong': [],        # 6-9 countries
            'moderate': [],      # 3-5 countries
            'weak': [],          # 2 countries
            'single': []         # 1 country only
        }

        for service, countries in service_coverage.items():
            country_count = len(countries)
            avg_quality = sum(service_quality[service]) / len(service_quality[service])

            # Skip services already in production with good coverage
            if service in self.production_services and country_count >= 10:
                coverage_tiers['complete'].append((service, countries, avg_quality))
            elif country_count >= 10:
                coverage_tiers['complete'].append((service, countries, avg_quality))
            elif country_count >= 6:
                coverage_tiers['strong'].append((service, countries, avg_quality))
            elif country_count >= 3:
                coverage_tiers['moderate'].append((service, countries, avg_quality))
            elif country_count == 2:
                coverage_tiers['weak'].append((service, countries, avg_quality))
            elif country_count == 1:
                coverage_tiers['single'].append((service, countries, avg_quality))

        return coverage_tiers

    def identify_missing_countries(self, service, existing_countries):
        """Identify which target countries are missing for a service."""
        missing = self.target_countries - existing_countries
        return sorted(missing)

    def calculate_expansion_priority(self, service, countries, quality):
        """Calculate expansion priority score."""
        country_count = len(countries)
        missing_count = len(self.target_countries - countries)

        # Priority factors
        quality_score = quality / 100  # 0-1 scale
        coverage_score = country_count / len(self.target_countries)  # 0-1 scale
        gap_urgency = 1 - coverage_score  # Higher score for more gaps

        # Business value multipliers
        business_value = 1.0
        if any(keyword in service for keyword in ['AI', 'OPENAI', 'ANTHROPIC', 'CHATGPT']):
            business_value = 1.5  # AI services are hot
        elif any(keyword in service for keyword in ['NETFLIX', 'DISNEY', 'SPOTIFY', 'YOUTUBE']):
            business_value = 1.3  # Entertainment is valuable
        elif any(keyword in service for keyword in ['MICROSOFT', 'GOOGLE', 'ADOBE', 'FIGMA']):
            business_value = 1.2  # Productivity tools

        # Combined priority score
        priority_score = (quality_score * 0.3 + gap_urgency * 0.5 + business_value * 0.2) * 100

        return priority_score, missing_count

    def show_coverage_analysis(self):
        """Show complete coverage analysis."""
        service_coverage, service_quality = self.analyze_country_coverage()
        coverage_tiers = self.categorize_services(service_coverage, service_quality)

        print(f"📊 Total services analyzed: {len(service_coverage)}")
        print(f"🎯 Target countries: {len(self.target_countries)} - {', '.join(sorted(self.target_countries))}")

        # Show complete services (can skip for expansion)
        complete_services = coverage_tiers['complete']
        print(f"\n✅ COMPLETE COVERAGE ({len(complete_services)} services) - Can skip:")
        for service, countries, quality in sorted(complete_services):
            print(f"  {service}: {len(countries)} countries ({quality:.1f} quality)")

        # Show expansion opportunities by priority
        expansion_opportunities = []

        for tier_name in ['strong', 'moderate', 'weak', 'single']:
            for service, countries, quality in coverage_tiers[tier_name]:
                if service not in self.production_services:  # Focus on non-production services
                    priority_score, missing_count = self.calculate_expansion_priority(service, countries, quality)
                    missing_countries = self.identify_missing_countries(service, countries)

                    expansion_opportunities.append({
                        'service': service,
                        'current_countries': len(countries),
                        'countries': sorted(countries),
                        'missing_countries': missing_countries,
                        'missing_count': missing_count,
                        'quality': quality,
                        'priority_score': priority_score,
                        'tier': tier_name
                    })

        # Sort by priority score
        expansion_opportunities.sort(key=lambda x: x['priority_score'], reverse=True)

        self.show_prioritized_expansion_list(expansion_opportunities)

        return expansion_opportunities

    def show_prioritized_expansion_list(self, opportunities):
        """Show prioritized list for country expansion."""
        print(f"\n🎯 PRIORITIZED COUNTRY EXPANSION LIST")
        print("=" * 50)
        print("Priority Score = Quality(30%) + Gap Urgency(50%) + Business Value(20%)")

        # Group by priority tiers
        high_priority = [o for o in opportunities if o['priority_score'] >= 70]
        medium_priority = [o for o in opportunities if 50 <= o['priority_score'] < 70]
        low_priority = [o for o in opportunities if o['priority_score'] < 50]

        print(f"\n🔥 HIGH PRIORITY (70+ score) - {len(high_priority)} services:")
        print("-" * 50)
        for i, opp in enumerate(high_priority, 1):
            print(f"{i:2}. {opp['service']} (Score: {opp['priority_score']:.1f})")
            print(f"    Current: {opp['current_countries']} countries - {', '.join(opp['countries'])}")
            print(f"    Missing: {opp['missing_count']} countries - {', '.join(opp['missing_countries'][:8])}")
            print(f"    Quality: {opp['quality']:.1f} | Tier: {opp['tier']}")
            print()

        print(f"\n⚡ MEDIUM PRIORITY (50-69 score) - {len(medium_priority)} services:")
        print("-" * 55)
        for i, opp in enumerate(medium_priority, 1):
            print(f"{i:2}. {opp['service']} (Score: {opp['priority_score']:.1f})")
            print(f"    Current: {opp['current_countries']} countries, Missing: {opp['missing_count']}")
            print(f"    Priority countries: {', '.join(opp['missing_countries'][:5])}")
            print()

        print(f"\n🔍 LOW PRIORITY (<50 score) - {len(low_priority)} services:")
        print("-" * 50)
        for i, opp in enumerate(low_priority, 1):
            print(f"{i:2}. {opp['service']} (Score: {opp['priority_score']:.1f}) - {opp['current_countries']} countries")

        # Show summary
        print(f"\n📋 EXPANSION SUMMARY:")
        print("-" * 25)
        total_missing = sum(o['missing_count'] for o in opportunities)
        print(f"Total expansion opportunities: {len(opportunities)} services")
        print(f"Total missing country documents: {total_missing}")
        print(f"High-impact services (70+ score): {len(high_priority)}")

        # Show top 5 recommendations
        print(f"\n🏆 TOP 5 RECOMMENDATIONS FOR IMMEDIATE EXPANSION:")
        print("-" * 55)
        for i, opp in enumerate(opportunities[:5], 1):
            missing_top = opp['missing_countries'][:5]
            print(f"{i}. {opp['service']}")
            print(f"   Priority countries: {', '.join(missing_top)}")
            print(f"   ROI: +{min(5, opp['missing_count'])} countries → {opp['current_countries'] + min(5, opp['missing_count'])} total")

    def generate_screenshot_targets(self, opportunities):
        """Generate specific screenshot targets for top opportunities."""
        print(f"\n📸 SCREENSHOT COLLECTION TARGETS")
        print("=" * 40)

        top_opportunities = opportunities[:10]  # Top 10 services

        for i, opp in enumerate(top_opportunities, 1):
            service = opp['service'].lower().replace(' ', '')
            missing = opp['missing_countries'][:8]  # Top 8 missing countries

            print(f"\n{i:2}. {opp['service']} (Priority: {opp['priority_score']:.1f})")
            print(f"   Screenshot targets:")
            for country in missing:
                country_code = country.lower()
                print(f"     {service}_{country_code}_YYYYMMDD_HHMMSS.png")

def main():
    analyzer = CountryCoverageAnalyzer()

    print("🌍 COUNTRY COVERAGE GAP ANALYSIS")
    print("=" * 60)

    # Run complete analysis
    opportunities = analyzer.show_coverage_analysis()

    # Generate screenshot targets
    analyzer.generate_screenshot_targets(opportunities)

    print(f"\n✅ Analysis complete!")
    print("Use this prioritized list to focus your country expansion efforts.")

if __name__ == "__main__":
    main()