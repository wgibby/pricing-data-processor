#!/usr/bin/env python3
"""
Split the giant Anthropic JSON file into separate country files
that match your existing database import format.
"""
import json
import os
from datetime import datetime

def split_anthropic_file(input_file="anthropic_pricing.json", output_dir="./results"):
    """Split the giant Anthropic file into separate country files."""
    
    print("🔄 Splitting Anthropic pricing data...")
    
    # Load the giant file
    try:
        with open(input_file, 'r') as f:
            data = json.load(f)
        print(f"✅ Loaded {input_file}")
    except FileNotFoundError:
        print(f"❌ File not found: {input_file}")
        return
    except json.JSONDecodeError as e:
        print(f"❌ Invalid JSON: {e}")
        return
    
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Process each country
    created_files = []
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    for country_code, country_data in data.items():
        # Validate the country data structure
        if not isinstance(country_data, dict):
            print(f"⚠️  Skipping {country_code} - invalid data structure")
            continue
        
        # Create the expected format for your import script
        formatted_data = {
            "website": country_data.get("website", "anthropic"),
            "country": country_data.get("country", country_code),
            "timestamp": country_data.get("timestamp", datetime.now().strftime("%Y-%m-%d")),
            "extraction_method": country_data.get("extraction_method", "manual_verified"),
            "extraction_notes": country_data.get("extraction_notes", ""),
            "plans": country_data.get("plans", [])
        }
        
        # Add metadata for import tracking
        formatted_data["_meta"] = {
            "source_file": input_file,
            "split_timestamp": datetime.now().isoformat(),
            "processing_method": "giant_file_split"
        }
        
        # Create filename matching your pattern
        output_filename = f"anthropic_{country_code}_{timestamp}_pricing.json"
        output_path = os.path.join(output_dir, output_filename)
        
        # Save the individual country file
        try:
            with open(output_path, 'w') as f:
                json.dump(formatted_data, f, indent=2)
            
            plans_count = len(formatted_data["plans"])
            print(f"✅ {country_code.upper():3}: {plans_count} plans → {output_filename}")
            created_files.append(output_path)
            
        except Exception as e:
            print(f"❌ Error saving {country_code}: {e}")
    
    print(f"\n📊 SUMMARY:")
    print(f"  Created {len(created_files)} files")
    print(f"  Output directory: {output_dir}")
    print(f"\n🎯 NEXT STEPS:")
    print(f"  1. Run: python import_to_mongodb.py --directory {output_dir}")
    print(f"  2. Your existing import script will work perfectly!")
    
    return created_files

def validate_split_files(output_dir="./results"):
    """Validate that the split files match your import format."""
    print("\n🔍 Validating split files...")
    
    pattern = os.path.join(output_dir, "anthropic_*_pricing.json")
    import glob
    
    files = glob.glob(pattern)
    if not files:
        print("❌ No Anthropic files found to validate")
        return False
    
    print(f"📁 Found {len(files)} Anthropic files")
    
    valid_count = 0
    for file_path in files:
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)
            
            # Check required fields
            required_fields = ["website", "country", "plans"]
            missing_fields = [field for field in required_fields if field not in data]
            
            if missing_fields:
                print(f"❌ {os.path.basename(file_path)}: Missing {missing_fields}")
            else:
                plans_count = len(data.get("plans", []))
                country = data.get("country", "?")
                print(f"✅ {os.path.basename(file_path)}: {country.upper()} - {plans_count} plans")
                valid_count += 1
                
        except Exception as e:
            print(f"❌ {os.path.basename(file_path)}: {e}")
    
    print(f"\n📊 Validation: {valid_count}/{len(files)} files are valid")
    return valid_count == len(files)

def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Split Anthropic giant file")
    parser.add_argument("--input", default="anthropic_pricing.json", help="Input giant JSON file")
    parser.add_argument("--output", default="./results", help="Output directory")
    parser.add_argument("--validate", action="store_true", help="Validate split files")
    
    args = parser.parse_args()
    
    print("📄 ANTHROPIC DATA SPLITTER")
    print("=" * 40)
    
    if args.validate:
        validate_split_files(args.output)
    else:
        # Split the file
        created_files = split_anthropic_file(args.input, args.output)
        
        if created_files:
            # Validate the results
            if validate_split_files(args.output):
                print("\n🎉 SUCCESS! Files are ready for MongoDB import!")
            else:
                print("\n⚠️  Some validation issues found - check the files")

if __name__ == "__main__":
    main()