#!/usr/bin/env python3
"""
Data cleaning script to normalize plan names in the pricing database.
Run this to fix existing data retroactively.

Usage:
    python clean_pricing_data.py --analyze                    # See what variations exist
    python clean_pricing_data.py --clean                      # Dry run of cleaning
    python clean_pricing_data.py --clean --execute            # Actually clean the data
    python clean_pricing_data.py --add-normalized             # Add normalized_name fields
"""
import pymongo
from pymongo import MongoClient
import re
from collections import defaultdict
import json
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get MongoDB connection string
MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    print("ERROR: MONGODB_URI environment variable not found!")
    print("Please set your MongoDB connection string in your .env file:")
    print("MONGODB_URI=mongodb+srv://username:password@cluster.mongodb.net/pricing_db")
    exit(1)

# Standardized plan name mappings based on your data
PLAN_NORMALIZATIONS = {
    # Netflix variations
    'netflix': {
        # Standard with ads variations (the ad-supported tier)
        'Standard with ads': [
            'standard with ads', 'standard with adverts', 'standard with advertising',
            'standard advertising subscription', 'basic with ads', 'basic with adverts',
            'basic with advertising'
        ],
        
        # Standard variations (the middle tier)
        'Standard': [
            'standard', 'standard plan', 'standard tier', 'standard subscription'
        ],
        
        # Premium variations (the top tier)
        'Premium': [
            'premium', 'premium plan', 'premium tier', 'premium subscription'
        ]
    },
    
    # Spotify variations
    'spotify': {
        'Individual': [
            'individual', 'premium individual', 'individual plan', 'premium',
            'personal'  # Added: personal should map to individual
        ],
        'Student': [
            'student', 'premium student', 'student plan', 'student discount',
            'students',  # Added: plural form
            'university'  # Added: university should map to student
        ],
        'Duo': [
            'duo', 'premium duo', 'duo plan'
        ],
        'Family': [
            'family', 'premium family', 'family plan'
        ]
    },
    
    # Notion variations
    'notion': {
        'Free': [
            'free', 'free plan', 'personal'
        ],
        'Plus': [
            'plus', 'plus plan', 'personal pro'
        ],
        'Business': [
            'business', 'business plan', 'team'
        ],
        'Enterprise': [
            'enterprise', 'enterprise plan'
        ]
    },
    
    # Zwift variations
    'zwift': {
        'Monthly': [
            'monthly', 'monthly subscription', 'monthly plan', 'monthly membership'
        ],
        'Annual': [
            'annual', 'annual subscription', 'annual plan', 'yearly', 'annual membership'
        ]
    },
    
    # Grammarly variations
    'grammarly': {
        'Free': [
            'free', 'free plan'
        ],
        'Premium': [
            'premium', 'premium plan'
        ],
        'Business': [
            'business', 'business plan'
        ]
    }
}

def normalize_plan_name(website, plan_name):
    """Normalize a plan name to the standard format."""
    if not plan_name:
        return plan_name
    
    website_lower = website.lower()
    plan_lower = plan_name.lower().strip()
    
    if website_lower not in PLAN_NORMALIZATIONS:
        # For unknown websites, just clean up the formatting
        return plan_name.strip()
    
    mappings = PLAN_NORMALIZATIONS[website_lower]
    
    # Find the canonical name for this plan
    for canonical_name, variations in mappings.items():
        if plan_lower in [v.lower() for v in variations]:
            return canonical_name
    
    # If no match found, return original with cleaned formatting
    return plan_name.strip()

def connect_to_db():
    """Connect to MongoDB database."""
    try:
        client = MongoClient(MONGODB_URI)
        # Test the connection
        client.admin.command('ping')
        print(f"✓ Connected to MongoDB successfully")
        return client
    except Exception as e:
        print(f"✗ Failed to connect to MongoDB: {e}")
        exit(1)

def analyze_plan_variations():
    """Analyze existing data to find plan name variations."""
    client = connect_to_db()
    db = client.pricing_db
    collection = db.pricing_data
    
    print("Analyzing existing plan name variations...")
    print("=" * 60)
    
    variations = defaultdict(lambda: defaultdict(set))
    document_count = 0
    plan_count = 0
    
    # Get all documents
    for doc in collection.find():
        document_count += 1
        website = doc.get('website', 'unknown')
        
        if 'plans' in doc:
            for plan in doc['plans']:
                plan_count += 1
                plan_name = plan.get('name', '')
                if plan_name:
                    variations[website][plan_name.lower()].add(plan_name)
    
    print(f"Analyzed {document_count} documents with {plan_count} total plans")
    print()
    
    # Print analysis
    for website, plans in variations.items():
        print(f"=== {website.upper()} ===")
        has_variations = False
        
        for plan_lower, variations_set in plans.items():
            if len(variations_set) > 1:
                has_variations = True
                print(f"  ⚠️  Variations found for '{plan_lower}':")
                for variation in sorted(variations_set):
                    normalized = normalize_plan_name(website, variation)
                    print(f"    - '{variation}' → '{normalized}'")
                print()
        
        if not has_variations:
            print(f"  ✓ No variations found (all plan names are consistent)")
            # Show what plans exist
            unique_plans = set()
            for variations_set in plans.values():
                unique_plans.update(variations_set)
            print(f"  Plans: {', '.join(sorted(unique_plans))}")
        print()
    
    client.close()
    return variations

def clean_existing_data(dry_run=True):
    """Clean existing data by normalizing plan names."""
    client = connect_to_db()
    db = client.pricing_db
    collection = db.pricing_data
    
    print("Cleaning existing data...")
    print(f"Mode: {'DRY RUN (no changes will be made)' if dry_run else 'LIVE MODE (changes will be saved)'}")
    print("=" * 60)
    
    updated_count = 0
    total_plans_updated = 0
    changes_log = []
    
    # Process all documents
    for doc in collection.find():
        doc_updated = False
        website = doc.get('website', '')
        country = doc.get('country', '')
        
        if 'plans' in doc and isinstance(doc['plans'], list):
            for plan in doc['plans']:
                if 'name' in plan:
                    original_name = plan['name']
                    normalized_name = normalize_plan_name(website, original_name)
                    
                    if original_name != normalized_name:
                        change_info = f"{website} ({country}): '{original_name}' → '{normalized_name}'"
                        print(f"  {change_info}")
                        changes_log.append(change_info)
                        
                        if not dry_run:
                            plan['name'] = normalized_name
                            # Also store the original name for reference
                            plan['original_name'] = original_name
                        
                        doc_updated = True
                        total_plans_updated += 1
        
        # Update the document if changes were made
        if doc_updated and not dry_run:
            try:
                collection.update_one(
                    {'_id': doc['_id']},
                    {'$set': {'plans': doc['plans'], 'updated_at': 'cleaned'}}
                )
                updated_count += 1
            except Exception as e:
                print(f"  ✗ Error updating document {doc['_id']}: {e}")
    
    print()
    print("=" * 60)
    print(f"SUMMARY:")
    print(f"Documents that would be updated: {updated_count}")
    print(f"Plans that would be normalized: {total_plans_updated}")
    
    if not dry_run:
        print(f"✓ Changes have been saved to the database")
        
        # Save changes log
        log_filename = f"pricing_cleanup_log_{int(time.time())}.txt"
        with open(log_filename, 'w') as f:
            f.write("Pricing Data Cleanup Log\n")
            f.write("=" * 40 + "\n\n")
            for change in changes_log:
                f.write(change + "\n")
        print(f"✓ Changes logged to {log_filename}")
    else:
        print("(No changes made - this was a dry run)")
        print("Run with --execute to actually make these changes")
    
    client.close()
    return updated_count, total_plans_updated

def add_normalized_field():
    """Add a 'normalized_name' field to preserve original names while normalizing."""
    client = connect_to_db()
    db = client.pricing_db
    collection = db.pricing_data
    
    print("Adding normalized_name fields...")
    print("=" * 60)
    
    updated_count = 0
    
    for doc in collection.find():
        doc_updated = False
        website = doc.get('website', '')
        
        if 'plans' in doc and isinstance(doc['plans'], list):
            for plan in doc['plans']:
                if 'name' in plan and 'normalized_name' not in plan:
                    original_name = plan['name']
                    normalized_name = normalize_plan_name(website, original_name)
                    plan['normalized_name'] = normalized_name
                    
                    if original_name != normalized_name:
                        print(f"  {website}: '{original_name}' → normalized: '{normalized_name}'")
                    
                    doc_updated = True
        
        if doc_updated:
            try:
                collection.update_one(
                    {'_id': doc['_id']},
                    {'$set': {'plans': doc['plans']}}
                )
                updated_count += 1
            except Exception as e:
                print(f"  ✗ Error updating document {doc['_id']}: {e}")
    
    print(f"✓ Added normalized_name fields to {updated_count} documents")
    client.close()

def test_connection():
    """Test the database connection and show basic info."""
    client = connect_to_db()
    db = client.pricing_db
    collection = db.pricing_data
    
    doc_count = collection.count_documents({})
    print(f"✓ Database connection successful")
    print(f"  Documents in pricing_data collection: {doc_count}")
    
    # Show sample websites
    websites = collection.distinct('website')
    print(f"  Websites: {', '.join(websites)}")
    
    # Show sample countries
    countries = collection.distinct('country')
    print(f"  Countries: {', '.join(countries)}")
    
    client.close()

if __name__ == "__main__":
    import argparse
    import time
    
    parser = argparse.ArgumentParser(description="Clean pricing data plan names")
    parser.add_argument("--test", action="store_true", help="Test database connection")
    parser.add_argument("--analyze", action="store_true", help="Analyze existing variations")
    parser.add_argument("--clean", action="store_true", help="Clean existing data")
    parser.add_argument("--add-normalized", action="store_true", help="Add normalized_name fields")
    parser.add_argument("--execute", action="store_true", help="Actually execute changes (not dry run)")
    
    args = parser.parse_args()
    
    if args.test:
        test_connection()
    
    if args.analyze:
        analyze_plan_variations()
    
    if args.clean:
        clean_existing_data(dry_run=not args.execute)
    
    if args.add_normalized:
        add_normalized_field()
    
    if not any([args.test, args.analyze, args.clean, args.add_normalized]):
        print("Pricing Data Cleaner")
        print("=" * 40)
        print("Usage:")
        print("  python clean_pricing_data.py --test                 # Test database connection")
        print("  python clean_pricing_data.py --analyze              # See what variations exist")
        print("  python clean_pricing_data.py --clean                # Preview cleaning changes")
        print("  python clean_pricing_data.py --clean --execute      # Actually clean the data")
        print("  python clean_pricing_data.py --add-normalized       # Add normalized_name fields")
        print()
        print("Recommended workflow:")
        print("  1. --test (verify connection)")
        print("  2. --analyze (see current variations)")
        print("  3. --clean (dry run to preview changes)")
        print("  4. --clean --execute (make the changes)")