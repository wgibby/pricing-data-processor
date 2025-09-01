#!/usr/bin/env python3
"""
Text-Based Batch Processor
Processes multiple screenshots using OCR→Claude text approach
Much cheaper and more accurate than image processing
"""
import os
import json
import sys
import glob
import time
import argparse
from datetime import datetime
from collections import defaultdict, Counter
from text_based_processor import TextBasedProcessor

class TextBatchProcessor:
    """Batch processor using text-based approach."""
    
    def __init__(self):
        self.processor = TextBasedProcessor()
        self.results = []
        self.failed_files = []
        self.processing_stats = {
            "total_processed": 0,
            "successful": 0,
            "failed": 0,
            "total_cost_estimate": 0.0,
            "total_plans_extracted": 0
        }
        
    def find_screenshots_to_process(self, directory="./screenshots", force_reprocess=False):
        """Find screenshots that need processing."""
        print(f"📁 Scanning for screenshots in {directory}...")
        
        # Find all PNG files recursively
        pattern = os.path.join(directory, "**", "*.png")
        all_screenshots = glob.glob(pattern, recursive=True)
        
        # Filter valid screenshots
        valid_screenshots = []
        for file_path in all_screenshots:
            filename = os.path.basename(file_path)
            if (not filename.endswith('_optimized.png') and 
                not filename.startswith('error_') and
                not filename.startswith('debug_') and
                '_' in filename and
                len(filename.split('_')) >= 3):  # website_country_timestamp format
                valid_screenshots.append(file_path)
        
        if not force_reprocess:
            # Check which ones already have text-based results
            existing_results = set()
            for result_file in glob.glob("*_text_processed_*.json"):
                # Extract base identifier from result filename
                parts = result_file.split('_text_processed_')
                if len(parts) >= 2:
                    base_identifier = parts[0]  # e.g., "spotify_au"
                    existing_results.add(base_identifier)
            
            # Filter out already processed
            unprocessed = []
            for screenshot in valid_screenshots:
                filename = os.path.basename(screenshot)
                parts = filename.replace('.png', '').split('_')
                if len(parts) >= 2:
                    base_identifier = f"{parts[0]}_{parts[1]}"  # website_country
                    if base_identifier not in existing_results:
                        unprocessed.append(screenshot)
                else:
                    unprocessed.append(screenshot)  # Process if unclear
            
            valid_screenshots = unprocessed
        
        print(f"  📊 Found {len(all_screenshots)} total PNG files")
        print(f"  📊 Found {len(valid_screenshots)} screenshots to process")
        
        if not force_reprocess:
            processed_count = len(glob.glob("*_text_processed_*.json"))
            print(f"  📊 Found {processed_count} already processed (skipping)")
        
        return valid_screenshots
    
    def extract_metadata_from_filename(self, file_path):
        """Extract website, country, and timestamp from filename."""
        filename = os.path.basename(file_path)
        parts = filename.replace('.png', '').split('_')
        
        if len(parts) >= 2:
            website = parts[0]
            country = parts[1]
            timestamp = '_'.join(parts[2:]) if len(parts) > 2 else 'unknown'
            return website, country, timestamp
        else:
            return None, None, None
    
    def process_batch(self, files, max_files=None, website_filter=None, country_filter=None, 
                     delay_between=1, save_failed_list=True):
        """Process a batch of screenshots with text-based approach."""
        
        if not files:
            print("❌ No files to process!")
            return
        
        # Apply filters
        if website_filter or country_filter:
            print(f"🔍 Applying filters...")
            if website_filter:
                print(f"  Website filter: {website_filter}")
            if country_filter:
                print(f"  Country filter: {country_filter}")
            
            filtered_files = []
            for file_path in files:
                website, country, _ = self.extract_metadata_from_filename(file_path)
                if website and country:
                    if website_filter and website.lower() != website_filter.lower():
                        continue
                    if country_filter and country.lower() != country_filter.lower():
                        continue
                    filtered_files.append(file_path)
            
            files = filtered_files
            print(f"  📊 After filtering: {len(files)} files")
        
        # Limit files if requested
        if max_files and len(files) > max_files:
            files = files[:max_files]
            print(f"📊 Limited to first {max_files} files")
        
        if not files:
            print("❌ No files match the criteria!")
            return
        
        # Start processing
        print(f"\n🚀 STARTING BATCH PROCESSING")
        print(f"📊 Processing {len(files)} files")
        print(f"💰 Estimated cost: ${len(files) * 0.015:.2f} (vs ${len(files) * 0.10:.2f} for image processing)")
        print(f"⏱️  Estimated time: {len(files) * (delay_between + 3):.0f} seconds")
        print("=" * 70)
        
        start_time = time.time()
        
        for i, file_path in enumerate(files):
            filename = os.path.basename(file_path)
            print(f"\n[{i+1:3d}/{len(files)}] {filename}")
            
            # Extract metadata
            website, country, timestamp = self.extract_metadata_from_filename(file_path)
            
            if not website or not country:
                print(f"  ⚠️  Skipping - invalid filename format")
                self.failed_files.append({
                    "file": filename,
                    "error": "Invalid filename format",
                    "website": "unknown",
                    "country": "unknown"
                })
                continue
            
            self.processing_stats["total_processed"] += 1
            
            # Process with text approach
            try:
                result = self.processor.process_with_text(file_path, website, country, debug=False)
                
                if result and "error" not in result:
                    # Success!
                    plans_count = len(result.get('plans', []))
                    
                    # Save the result to file
                    results_dir = "./results"
                    os.makedirs(results_dir, exist_ok=True)
                    
                    output_filename = f"{website}_{country}_text_processed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                    output_path = os.path.join(results_dir, output_filename)
                    
                    with open(output_path, 'w') as f:
                        json.dump(result, f, indent=2)
                    
                    result_info = {
                        "file": filename,
                        "website": website,
                        "country": country,
                        "timestamp": timestamp,
                        "plans_count": plans_count,
                        "processing_time": time.time(),
                        "method": "text_only",
                        "output_file": output_path
                    }
                    
                    self.results.append(result_info)
                    self.processing_stats["successful"] += 1
                    self.processing_stats["total_plans_extracted"] += plans_count
                    self.processing_stats["total_cost_estimate"] += 0.015  # ~$0.015 per text request
                    
                    # Show quick summary
                    print(f"  ✅ Success: {plans_count} plans extracted")
                    print(f"  💾 Saved to: {output_path}")
                    
                    # Show first few plans
                    for j, plan in enumerate(result.get('plans', [])[:2]):
                        name = plan.get('name', 'Unknown')[:25]
                        price = plan.get('price', 'N/A')
                        currency = plan.get('currency', '')
                        print(f"    📋 {name}: {price} {currency}")
                
                else:
                    # Failed
                    error_msg = result.get('error', 'Unknown error') if result else 'Processing returned None'
                    print(f"  ❌ Failed: {error_msg}")
                    
                    self.failed_files.append({
                        "file": filename,
                        "website": website,
                        "country": country,
                        "error": error_msg
                    })
                    self.processing_stats["failed"] += 1
                
            except Exception as e:
                print(f"  💥 Exception: {e}")
                self.failed_files.append({
                    "file": filename,
                    "website": website,
                    "country": country,
                    "error": str(e)
                })
                self.processing_stats["failed"] += 1
            
            # Progress indicator
            progress = (i + 1) / len(files) * 100
            elapsed = time.time() - start_time
            eta = (elapsed / (i + 1)) * (len(files) - i - 1) if i > 0 else 0
            print(f"  📊 Progress: {progress:.1f}% | ETA: {eta:.0f}s | Elapsed: {elapsed:.0f}s")
            
            # Delay between requests (can be shorter since it's cheaper)
            if i < len(files) - 1:
                time.sleep(delay_between)
        
        # Final summary
        elapsed_time = time.time() - start_time
        self.print_batch_summary(elapsed_time)
        
        # Save failed files list
        if save_failed_list and self.failed_files:
            failed_filename = f"failed_files_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(failed_filename, 'w') as f:
                json.dump(self.failed_files, f, indent=2)
            print(f"💾 Failed files list saved to: {failed_filename}")
    
    def print_batch_summary(self, elapsed_time):
        """Print comprehensive batch processing summary."""
        stats = self.processing_stats
        
        print(f"\n{'='*80}")
        print(f"📊 BATCH PROCESSING COMPLETE")
        print(f"{'='*80}")
        print(f"⏱️  Total time: {elapsed_time/60:.1f} minutes ({elapsed_time:.0f} seconds)")
        print(f"📁 Files processed: {stats['total_processed']}")
        print(f"✅ Successful: {stats['successful']}")
        print(f"❌ Failed: {stats['failed']}")
        print(f"📋 Total plans extracted: {stats['total_plans_extracted']}")
        print(f"💰 Estimated cost: ${stats['total_cost_estimate']:.2f}")
        
        if stats['total_processed'] > 0:
            success_rate = stats['successful'] / stats['total_processed'] * 100
            avg_plans = stats['total_plans_extracted'] / stats['successful'] if stats['successful'] > 0 else 0
            print(f"📈 Success rate: {success_rate:.1f}%")
            print(f"📊 Average plans per file: {avg_plans:.1f}")
        
        # Website breakdown
        if self.results:
            print(f"\n📊 RESULTS BY WEBSITE:")
            print("-" * 40)
            website_stats = defaultdict(lambda: {"count": 0, "plans": 0})
            for result in self.results:
                website = result["website"]
                website_stats[website]["count"] += 1
                website_stats[website]["plans"] += result["plans_count"]
            
            for website, data in sorted(website_stats.items()):
                avg_plans = data["plans"] / data["count"] if data["count"] > 0 else 0
                print(f"  {website.upper():12}: {data['count']:2d} files, {data['plans']:3d} total plans ({avg_plans:.1f} avg)")
        
        # Country breakdown
        if self.results:
            print(f"\n🌍 RESULTS BY COUNTRY:")
            print("-" * 40)
            country_stats = defaultdict(lambda: {"count": 0, "plans": 0})
            for result in self.results:
                country = result["country"]
                country_stats[country]["count"] += 1
                country_stats[country]["plans"] += result["plans_count"]
            
            for country, data in sorted(country_stats.items()):
                avg_plans = data["plans"] / data["count"] if data["count"] > 0 else 0
                print(f"  {country.upper():3}: {data['count']:2d} files, {data['plans']:3d} total plans ({avg_plans:.1f} avg)")
        
        # Failed files details
        if self.failed_files:
            print(f"\n❌ FAILED FILES ({len(self.failed_files)}):")
            print("-" * 50)
            
            # Group by error type
            error_types = Counter(f["error"] for f in self.failed_files)
            for error, count in error_types.most_common():
                print(f"  {count:2d}x: {error}")
            
            print(f"\n   Detailed failed files:")
            for failed in self.failed_files[:10]:  # Show first 10
                print(f"     {failed['file']:30} - {failed['error']}")
            
            if len(self.failed_files) > 10:
                print(f"     ... and {len(self.failed_files) - 10} more")
        
        # Next steps
        print(f"\n🎯 NEXT STEPS:")
        if stats['successful'] > 0:
            print(f"✅ {stats['successful']} JSON files created and ready to use!")
            print(f"💡 You can now import these to your database or analyze them")
        
        if self.failed_files:
            print(f"🔧 Review {len(self.failed_files)} failed files")
            print(f"💡 Check failed_files_*.json for details")
        
        print(f"\n💰 COST COMPARISON:")
        image_cost = stats['total_processed'] * 0.10
        text_cost = stats['total_cost_estimate']
        savings = image_cost - text_cost
        print(f"  Text-based cost:  ${text_cost:.2f}")
        print(f"  Image-based cost: ${image_cost:.2f}")
        print(f"  💎 You saved:     ${savings:.2f} ({savings/image_cost*100:.0f}% savings!)")
        print(f"{'='*80}")

def main():
    """Main entry point for text-based batch processing."""
    parser = argparse.ArgumentParser(description="Text-based batch processor")
    
    # File selection
    parser.add_argument("--directory", default="./screenshots", help="Directory to scan")
    parser.add_argument("--max-files", type=int, help="Maximum files to process")
    
    # Filters
    parser.add_argument("--website", help="Filter to specific website")
    parser.add_argument("--country", help="Filter to specific country")
    
    # Processing options
    parser.add_argument("--force-reprocess", action="store_true", help="Reprocess existing files")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between requests (seconds)")
    
    # Output options
    parser.add_argument("--no-failed-list", action="store_true", help="Don't save failed files list")
    
    args = parser.parse_args()
    
    print("🔤 TEXT-BASED BATCH PROCESSOR")
    print("=" * 50)
    print("✅ Much cheaper than image processing!")
    print("✅ More accurate pricing extraction!")
    print("✅ Faster processing!")
    print()
    
    if args.directory:
        print(f"📁 Scan directory: {args.directory}")
    if args.website:
        print(f"🌐 Website filter: {args.website}")
    if args.country:
        print(f"🌍 Country filter: {args.country}")
    if args.max_files:
        print(f"📊 Max files: {args.max_files}")
    if args.force_reprocess:
        print(f"🔄 Force reprocess: Yes")
    print(f"⏱️  Delay between requests: {args.delay}s")
    print()
    
    # Initialize processor
    processor = TextBatchProcessor()
    
    # Check if OCR is available
    if not processor.processor.ocr_available:
        print("❌ OCR not available. Please install tesseract:")
        print("   Mac: brew install tesseract")
        print("   Ubuntu: apt install tesseract-ocr")
        return
    
    # Find files to process
    files = processor.find_screenshots_to_process(
        directory=args.directory,
        force_reprocess=args.force_reprocess
    )
    
    if not files:
        print("✅ No files to process! All screenshots may already be processed.")
        print("   Use --force-reprocess to reprocess existing files.")
        return
    
    # Process the batch
    processor.process_batch(
        files,
        max_files=args.max_files,
        website_filter=args.website,
        country_filter=args.country,
        delay_between=args.delay,
        save_failed_list=not args.no_failed_list
    )

if __name__ == "__main__":
    main()