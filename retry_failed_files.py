#!/usr/bin/env python3
"""
Retry Failed Files
Reprocesses specific failed files with enhanced JSON parsing
"""
import os
import json
import sys
from text_based_processor import TextBasedProcessor
from datetime import datetime

def retry_failed_files(failed_files_json_path):
    """Retry processing files from a failed_files JSON."""

    # Load failed files list
    with open(failed_files_json_path, 'r') as f:
        failed_files = json.load(f)

    print(f"🔄 RETRYING {len(failed_files)} FAILED FILES")
    print("=" * 70)

    processor = TextBasedProcessor()
    results = []
    still_failed = []

    for i, failed_entry in enumerate(failed_files):
        filename = failed_entry['file']
        website = failed_entry['website']
        country = failed_entry['country']

        print(f"\n[{i+1}/{len(failed_files)}] Retrying: {filename}")
        print(f"  Website: {website}, Country: {country}")

        # Find the file
        file_path = os.path.join("screenshots", filename)
        if not os.path.exists(file_path):
            print(f"  ❌ File not found: {file_path}")
            still_failed.append(failed_entry)
            continue

        # Retry processing
        try:
            result = processor.process_with_text(file_path, website, country, debug=True)

            if result and "error" not in result:
                # Success!
                plans_count = len(result.get('plans', []))
                print(f"  ✅ SUCCESS! Extracted {plans_count} plans")

                # Save result
                results_dir = "./results"
                os.makedirs(results_dir, exist_ok=True)

                output_filename = f"{website}_{country}_text_processed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                output_path = os.path.join(results_dir, output_filename)

                with open(output_path, 'w') as f:
                    json.dump(result, f, indent=2)

                results.append({
                    "file": filename,
                    "website": website,
                    "country": country,
                    "plans": plans_count,
                    "output": output_filename
                })
            else:
                # Still failed
                error_msg = result.get('error', 'Unknown error')
                print(f"  ❌ Still failed: {error_msg}")

                # Save raw response if available for debugging
                if 'raw_response' in result:
                    debug_filename = f"debug_{website}_{country}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                    with open(debug_filename, 'w') as f:
                        f.write("=== RAW CLAUDE RESPONSE ===\n")
                        f.write(result['raw_response'])
                    print(f"  💾 Raw response saved to: {debug_filename}")

                still_failed.append({
                    "file": filename,
                    "website": website,
                    "country": country,
                    "error": error_msg
                })

        except Exception as e:
            print(f"  ❌ Exception: {e}")
            still_failed.append({
                "file": filename,
                "website": website,
                "country": country,
                "error": str(e)
            })

    # Print summary
    print("\n" + "=" * 70)
    print("📊 RETRY SUMMARY")
    print("=" * 70)
    print(f"✅ Succeeded: {len(results)}")
    print(f"❌ Still failed: {len(still_failed)}")
    print(f"📈 Success rate: {len(results) / len(failed_files) * 100:.1f}%")

    if results:
        print(f"\n✅ SUCCESSFUL FILES:")
        for r in results:
            print(f"  {r['file']} → {r['output']} ({r['plans']} plans)")

    if still_failed:
        print(f"\n❌ STILL FAILED FILES:")
        for f in still_failed:
            print(f"  {f['file']}: {f['error']}")

        # Save still-failed list
        still_failed_path = f"still_failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(still_failed_path, 'w') as f:
            json.dump(still_failed, f, indent=2)
        print(f"\n💾 Still-failed list saved to: {still_failed_path}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python retry_failed_files.py <failed_files_json_path>")
        print("Example: python retry_failed_files.py failed_files_20251006_171634.json")
        sys.exit(1)

    failed_files_path = sys.argv[1]

    if not os.path.exists(failed_files_path):
        print(f"❌ File not found: {failed_files_path}")
        sys.exit(1)

    retry_failed_files(failed_files_path)
