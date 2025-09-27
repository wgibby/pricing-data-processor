#!/usr/bin/env python3
"""
Quick script to check MongoDB collections and confirm pricing_data_production exists.
"""
import pymongo
from pymongo import MongoClient
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get MongoDB connection string
MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    print("ERROR: MONGODB_URI environment variable not found!")
    exit(1)

def check_collections():
    """Check what collections exist in the pricing_db database."""
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db

    # List all collections
    collections = db.list_collection_names()

    print("📊 MONGODB COLLECTIONS IN pricing_db:")
    print("=" * 50)

    for collection_name in sorted(collections):
        collection = db[collection_name]
        count = collection.count_documents({})
        print(f"  {collection_name}: {count} documents")

        if collection_name == 'pricing_data_production':
            print("    ✅ Production collection exists!")

            # Show sample document structure
            sample = collection.find_one()
            if sample:
                print("    📋 Sample document keys:", list(sample.keys()))

    if 'pricing_data_production' not in collections:
        print("  ❌ pricing_data_production collection not found yet")
        print("  💡 It will be created when you first promote data")

    print(f"\n📈 Total collections: {len(collections)}")

if __name__ == "__main__":
    check_collections()