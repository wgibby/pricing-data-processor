# utils.py
# --------
import os
from PIL import Image
import base64

def optimize_screenshot(image_path, max_width=1600, max_height=6000, quality=85):
    """
    Optimize a screenshot for the Claude API:
    1. Resize if larger than max dimensions (Claude's API limit is 8000 pixels)
    2. Compress to reduce file size
    3. Return the optimized image path
    """
    try:
        # Get the original file's name parts
        file_dir = os.path.dirname(image_path)
        file_name = os.path.basename(image_path)
        file_base, file_ext = os.path.splitext(file_name)
        
        # Create a new filename for the optimized image
        optimized_path = os.path.join(file_dir, f"{file_base}_optimized{file_ext}")
        
        # Open and process the image
        with Image.open(image_path) as img:
            # Get original dimensions
            orig_width, orig_height = img.size
            print(f"  Original image dimensions: {orig_width}x{orig_height}")
            
            # Check if resize is needed
            resize_needed = orig_width > max_width or orig_height > max_height
            
            if resize_needed:
                # Calculate scaling factor to fit within max dimensions
                width_ratio = max_width / orig_width if orig_width > max_width else 1
                height_ratio = max_height / orig_height if orig_height > max_height else 1
                
                # Use the smaller ratio to ensure both dimensions are within limits
                scale_factor = min(width_ratio, height_ratio)
                
                # Calculate new dimensions
                new_width = int(orig_width * scale_factor)
                new_height = int(orig_height * scale_factor)
                
                # Resize the image
                img = img.resize((new_width, new_height), Image.LANCZOS)
                print(f"  Resized image from {orig_width}x{orig_height} to {new_width}x{new_height}")
            
            # Save the optimized image
            img.save(optimized_path, optimize=True, quality=quality)
            
            # Calculate size reduction
            original_size = os.path.getsize(image_path)
            optimized_size = os.path.getsize(optimized_path)
            reduction_percent = (1 - (optimized_size / original_size)) * 100
            
            print(f"  Optimized image: {original_size/1024:.1f}KB → {optimized_size/1024:.1f}KB ({reduction_percent:.1f}% reduction)")
            
            return optimized_path
            
    except Exception as e:
        print(f"  Warning: Could not optimize image {image_path}: {e}")
        return image_path  # Return original path if optimization fails

def encode_image(image_path):
    """Encode image to base64."""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')
    
def get_image_dimensions(image_path):
    """
    Get the dimensions of an image.
    
    Args:
        image_path: Path to the image
        
    Returns:
        Tuple of (width, height) or None if error
    """
    try:
        with Image.open(image_path) as img:
            return img.size
    except Exception as e:
        print(f"  Error getting image dimensions for {image_path}: {e}")
        return None

def clean_text(text):
    """
    Clean and normalize text for better API processing.
    
    Args:
        text: Input text string
        
    Returns:
        Cleaned text string
    """
    if not text:
        return ""
        
    # Replace tabs with spaces
    text = text.replace('\t', ' ')
    
    # Replace multiple spaces with a single space
    text = ' '.join(text.split())
    
    # Normalize line endings
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    
    # Remove unnecessary blank lines
    lines = text.split('\n')
    clean_lines = []
    prev_blank = False
    
    for line in lines:
        is_blank = line.strip() == ''
        
        # Don't add consecutive blank lines
        if is_blank and prev_blank:
            continue
            
        clean_lines.append(line)
        prev_blank = is_blank
    
    return '\n'.join(clean_lines)