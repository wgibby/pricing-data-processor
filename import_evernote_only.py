#!/usr/bin/env python3
"""
Import only Evernote JSON files to MongoDB.
"""
import os
import json
import glob
from pymongo import MongoClient
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    raise ValueError("Please set the MONGODB_URI environment variable in .env file")

def import_evernote_files():
    """Import only Evernote JSON files from results directory."""
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db
    collection = db.pricing_data

    # Get only Evernote JSON files
    json_files = glob.glob("results/evernote*.json")

    if not json_files:
        print("No Evernote JSON files found in results/")
        return

    print(f"Found {len(json_files)} Evernote JSON files to import")
    print("=" * 50)

    imported_count = 0

    for file_path in sorted(json_files):
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)

            # Add metadata
            filename = os.path.basename(file_path)
            data['_meta'] = {
                'source_file': filename,
                'import_timestamp': datetime.now().isoformat(),
                'updated_at': datetime.now().isoformat()
            }

            # Normalize website name to uppercase
            website = data.get('website', '').upper()
            data['website'] = website

            country = data.get('country', '').upper()
            data['country'] = country

            # Insert (should not exist since we just deleted all)
            collection.insert_one(data)
            print(f"✅ Imported: {website} - {country} ({filename})")
            imported_count += 1

        except Exception as e:
            print(f"❌ Error importing {file_path}: {e}")

    print("=" * 50)
    print(f"✅ Import complete!")
    print(f"   Imported: {imported_count} documents")

    # Verify
    evernote_count = collection.count_documents({'website': 'EVERNOTE'})
    print(f"   Evernote in staging: {evernote_count} documents")

if __name__ == "__main__":
    import_evernote_files()
