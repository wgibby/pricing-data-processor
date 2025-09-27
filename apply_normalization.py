#!/usr/bin/env python3
"""
Apply normalization to pricing_data collection.
"""
import sys
sys.path.append('.')
from normalize_pricing_data import PricingDataNormalizer

def apply_normalization_dry_run():
    """Apply normalization in dry run mode first."""
    normalizer = PricingDataNormalizer()

    print("🧪 APPLYING NORMALIZATION (DRY RUN)")
    print("=" * 50)

    # Run dry run first
    normalizer.apply_normalizations(dry_run=True)

    return True

def apply_normalization_live():
    """Apply normalization to live database."""
    normalizer = PricingDataNormalizer()

    print("⚡ APPLYING NORMALIZATION (LIVE)")
    print("=" * 40)

    # Apply to live database
    normalizer.apply_normalizations(dry_run=False)

    return True

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--live":
        apply_normalization_live()
    else:
        apply_normalization_dry_run()