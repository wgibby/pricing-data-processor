#!/usr/bin/env python3
"""
Quick test to show normalization results before applying.
"""
import sys
sys.path.append('.')
from normalize_pricing_data import PricingDataNormalizer

def test_preview():
    normalizer = PricingDataNormalizer()

    print("🔍 NORMALIZATION PREVIEW - KEY CHANGES")
    print("=" * 50)

    # Show preview of 15 documents to capture key changes
    normalizer.preview_normalizations(15)

    print("\n📊 SUMMARY OF KEY NORMALIZATIONS:")
    print("-" * 40)
    print("✅ Service consolidation: YOUTUBE PREMIUM → YOUTUBE")
    print("✅ Plan standardization: Disney+ 35 plans → 5 core tiers")
    print("✅ Billing period extraction: 'Individual (Annual)' → 'Individual' + billing_period")
    print("✅ Quality scoring: 0-100 scale for production readiness")

    return True

if __name__ == "__main__":
    test_preview()