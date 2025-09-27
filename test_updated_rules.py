#!/usr/bin/env python3
"""
Test the updated normalization rules for Audible and Spotify.
"""
import sys
sys.path.append('.')
from normalize_pricing_data import PricingDataNormalizer
import pymongo
from pymongo import MongoClient
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

MONGODB_URI = os.getenv('MONGODB_URI')

def test_updated_rules():
    """Test specific cases for Audible and Spotify with updated rules."""
    normalizer = PricingDataNormalizer()
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db
    collection = db.pricing_data

    print("🧪 TESTING UPDATED NORMALIZATION RULES")
    print("=" * 50)

    # Test Audible with credits
    print("\n1️⃣ AUDIBLE CREDIT PRESERVATION TEST")
    print("-" * 35)

    audible_doc = collection.find_one({'website': 'audible', 'country': 'us'})
    if audible_doc:
        print("BEFORE:")
        for i, plan in enumerate(audible_doc.get('plans', [])[:5], 1):
            print(f"  {i}. {plan.get('name', 'N/A')}")

        normalized = normalizer.normalize_document(audible_doc)
        print("\nAFTER:")
        for i, plan in enumerate(normalized.get('plans', [])[:5], 1):
            name = plan.get('name', 'N/A')
            billing = plan.get('billing_period', '')
            billing_text = f" [{billing}]" if billing else ""
            print(f"  {i}. {name}{billing_text}")

        # Check for credit preservation
        original_credit_plan = None
        normalized_credit_plan = None

        for plan in audible_doc.get('plans', []):
            if 'credit' in plan.get('name', '').lower():
                original_credit_plan = plan.get('name')
                break

        for plan in normalized.get('plans', []):
            if 'credit' in plan.get('name', '').lower():
                normalized_credit_plan = plan.get('name')
                break

        if original_credit_plan and normalized_credit_plan:
            print(f"\n✅ Credit preservation:")
            print(f"   Original: {original_credit_plan}")
            print(f"   Normalized: {normalized_credit_plan}")
        else:
            print(f"\n❌ No credit plans found to test")

    # Test Spotify Audiobooks Access
    print("\n2️⃣ SPOTIFY AUDIOBOOKS ACCESS TEST")
    print("-" * 33)

    spotify_doc = collection.find_one({'website': 'spotify', 'country': 'us'})
    if spotify_doc:
        print("BEFORE:")
        for i, plan in enumerate(spotify_doc.get('plans', []), 1):
            print(f"  {i}. {plan.get('name', 'N/A')}")

        normalized = normalizer.normalize_document(spotify_doc)
        print("\nAFTER:")
        for i, plan in enumerate(normalized.get('plans', []), 1):
            name = plan.get('name', 'N/A')
            billing = plan.get('billing_period', '')
            billing_text = f" [{billing}]" if billing else ""
            print(f"  {i}. {name}{billing_text}")

        # Check if Audiobooks Access is preserved
        has_audiobooks_original = any('audiobooks' in plan.get('name', '').lower()
                                    for plan in spotify_doc.get('plans', []))
        has_audiobooks_normalized = any('audiobooks' in plan.get('name', '').lower()
                                      for plan in normalized.get('plans', []))

        if has_audiobooks_original:
            if has_audiobooks_normalized:
                print(f"\n✅ Audiobooks Access preserved as distinct plan")
            else:
                print(f"\n❌ Audiobooks Access was incorrectly normalized")
        else:
            print(f"\n❓ No Audiobooks Access plan found in original data")

    print(f"\n✅ Updated rules test complete!")

if __name__ == "__main__":
    test_updated_rules()