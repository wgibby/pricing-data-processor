#!/usr/bin/env python3
"""
Crop Dropbox screenshots to remove top section and retain only the comparison table.
Creates backups of originals before modifying.
"""

import os
import shutil
from pathlib import Path
from PIL import Image
import glob

def crop_dropbox_screenshots(crop_percentage=0.24, dry_run=False):
    """
    Crop Dropbox screenshots to remove top section.

    Args:
        crop_percentage: Percentage of image height to crop from top (default 0.27 = 27%)
        dry_run: If True, only show what would be done without making changes
    """
    # Setup paths
    screenshots_dir = Path("./screenshots")
    backup_dir = Path("./screenshots_backup")

    # Find all Dropbox screenshots
    dropbox_files = list(screenshots_dir.glob("dropbox*.png"))

    if not dropbox_files:
        print("No Dropbox screenshots found in ./screenshots/")
        return

    print(f"Found {len(dropbox_files)} Dropbox screenshot(s)")
    print(f"Crop percentage: {crop_percentage * 100}%")
    print(f"Dry run mode: {dry_run}")
    print("-" * 60)

    if not dry_run:
        # Create backup directory if it doesn't exist
        backup_dir.mkdir(exist_ok=True)
        print(f"Backup directory: {backup_dir}")

    for img_path in dropbox_files:
        print(f"\nProcessing: {img_path.name}")

        # Open image to get dimensions
        with Image.open(img_path) as img:
            width, height = img.size
            crop_pixels = int(height * crop_percentage)
            new_height = height - crop_pixels

            print(f"  Original size: {width}x{height}")
            print(f"  Cropping top {crop_pixels}px ({crop_percentage * 100}%)")
            print(f"  New size: {width}x{new_height}")

            if dry_run:
                print(f"  [DRY RUN] Would backup to: {backup_dir / img_path.name}")
                print(f"  [DRY RUN] Would crop and save to: {img_path}")
            else:
                # Backup original
                backup_path = backup_dir / img_path.name
                shutil.copy2(img_path, backup_path)
                print(f"  ✓ Backed up to: {backup_path}")

                # Crop image (remove top portion)
                # Box format: (left, top, right, bottom)
                cropped = img.crop((0, crop_pixels, width, height))

                # Save cropped image (overwrite original)
                cropped.save(img_path)
                print(f"  ✓ Cropped and saved to: {img_path}")

    print("\n" + "=" * 60)
    if dry_run:
        print("DRY RUN COMPLETE - No changes made")
        print("Run with --execute to apply changes")
    else:
        print("CROPPING COMPLETE")
        print(f"Original files backed up to: {backup_dir}")
        print(f"Cropped files saved to: {screenshots_dir}")

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Crop Dropbox screenshots to remove top section")
    parser.add_argument("--crop-percentage", type=float, default=0.27,
                      help="Percentage of image height to crop from top (default: 0.27)")
    parser.add_argument("--execute", action="store_true",
                      help="Execute the crop (default is dry-run mode)")

    args = parser.parse_args()

    # Run in dry-run mode unless --execute is specified
    crop_dropbox_screenshots(
        crop_percentage=args.crop_percentage,
        dry_run=not args.execute
    )
