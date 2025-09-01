#!/usr/bin/env python3
"""
Script to import pricing JSON files into MongoDB Atlas.
"""
import os
import json
import glob
from pymongo import MongoClient
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Get MongoDB connection string from environment variable
MONGODB_URI = os.getenv('MONGODB_URI')

if not MONGODB_URI:
    raise ValueError("Please set the MONGODB_URI environment variable in .env file")

def import_json_files(directory, collection_name="pricing_data"):
    """
    Import all JSON files from a directory into MongoDB.
    
    Args:
        directory: Directory containing JSON files
        collection_name: MongoDB collection name
    """
    # Connect to MongoDB
    client = MongoClient(MONGODB_URI)
    db = client.pricing_db  # Database name
    collection = db[collection_name]
    
    # Get all JSON files in the directory
    json_files = glob.glob(os.path.join(directory, "*.json"))
    
    if not json_files:
        print(f"No JSON files found in {directory}")
        return
    
    print(f"Found {len(json_files)} JSON files to import")
    
    # Import each file
    for file_path in json_files:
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
            
            # Check if a document for this website/country already exists
            query = {
                'website': data.get('website'),
                'country': data.get('country')
            }
            
            # Update if exists, insert otherwise
            existing = collection.find_one(query)
            if existing:
                print(f"Updating existing record for {data.get('website')} ({data.get('country')})")
                collection.update_one(query, {'$set': data})
            else:
                print(f"Inserting new record for {data.get('website')} ({data.get('country')})")
                collection.insert_one(data)
                
            print(f"Successfully imported {filename}")
            
        except Exception as e:
            print(f"Error importing {file_path}: {e}")
    
    print(f"Import complete. Total documents in collection: {collection.count_documents({})}")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Import pricing JSON files into MongoDB")
    parser.add_argument("--directory", default="./results", help="Directory containing JSON files")
    parser.add_argument("--collection", default="pricing_data", help="MongoDB collection name")
    
    args = parser.parse_args()
    
    import_json_files(args.directory, args.collection)