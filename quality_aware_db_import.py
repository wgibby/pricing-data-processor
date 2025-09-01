#!/usr/bin/env python3
"""
Quality-Aware MongoDB Import
Only imports high-quality validated pricing data
"""
import os
import json
import glob
from pymongo import MongoClient
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
MONGODB_URI = os.getenv('MONGODB_URI')

def import_validated_pricing_data(directory, min_quality="MEDIUM"):
    """Import pricing data with quality filtering."""
    
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db
    collection = db.pricing_data
    
    # Find validated JSON files
    pattern = os.path.join(directory, "*_pricing_validated.json")
    files = glob.glob(pattern)
    
    if not files:
        print("No validated pricing files found")
        return
    
    print(f"Found {len(files)} validated files")
    
    imported = 0
    skipped_quality = 0
    skipped_existing = 0
    
    for file_path in files:
        with open(file_path, 'r') as f:
            data = json.load(f)
        
        # Check quality tier
        quality_tier = data.get("validation", {}).get("quality_tier", "LOW")
        
        if quality_tier == "LOW" and min_quality in ["MEDIUM", "HIGH"]:
            print(f"  SKIP (quality): {os.path.basename(file_path)} - {quality_tier}")
            skipped_quality += 1
            continue
        
        if quality_tier == "MEDIUM" and min_quality == "HIGH":
            print(f"  SKIP (quality): {os.path.basename(file_path)} - {quality_tier}")
            skipped_quality += 1
            continue
        
        # Check if already exists
        query = {
            'website': data.get('website'),
            'country': data.get('country')
        }
        
        existing = collection.find_one(query)
        
        # Add import metadata
        data['_import_meta'] = {
            'imported_at': datetime.now().isoformat(),
            'source_file': os.path.basename(file_path),
            'quality_tier': quality_tier,
            'validation_confidence': data.get("validation", {}).get("quality_score", 0)
        }
        
        if existing:
            # Update existing record
            collection.update_one(query, {'$set': data})
            print(f"  UPDATE: {data['website']} {data['country']} ({quality_tier})")
        else:
            # Insert new record
            collection.insert_one(data)
            print(f"  INSERT: {data['website']} {data['country']} ({quality_tier})")
        
        imported += 1
    
    print(f"\nImport Summary:")
    print(f"  Imported: {imported}")
    print(f"  Skipped (quality): {skipped_quality}")
    print(f"  Total in collection: {collection.count_documents({})}")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Import validated pricing data")
    parser.add_argument("--directory", default="./results", help="Directory with validated JSON files")
    parser.add_argument("--min-quality", choices=["LOW", "MEDIUM", "HIGH"], default="MEDIUM", help="Minimum quality to import")
    
    args = parser.parse_args()
    
    import_validated_pricing_data(args.directory, args.min_quality)