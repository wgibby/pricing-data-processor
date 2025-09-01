#!/usr/bin/env python3
"""
Text-Based Processor
Processes screenshots using OCR→Claude text approach for cheaper and more accurate pricing extraction
"""
import os
import json
import re
import time
import requests
from datetime import datetime
from dotenv import load_dotenv
from PIL import Image
import pytesseract

# Load environment variables
load_dotenv()
ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY')

class TextBasedProcessor:
    """Processes screenshots using OCR → text → Claude approach."""
    
    def __init__(self):
        self.ocr_available = self.check_ocr_availability()
        self.api_key = ANTHROPIC_API_KEY
        
    def check_ocr_availability(self):
        """Check if Tesseract OCR is available."""
        try:
            pytesseract.get_tesseract_version()
            return True
        except Exception as e:
            print(f"⚠️ OCR not available: {e}")
            return False
    
    def extract_text_from_image(self, image_path):
        """Extract text from image using OCR."""
        if not self.ocr_available:
            return {"error": "OCR not available"}
        
        try:
            image = Image.open(image_path)
            
            # Use different OCR configurations for better text extraction
            configs = [
                '--psm 6',  # Uniform block of text
                '--psm 8',  # Single word
                '--psm 11', # Sparse text
                '--psm 13'  # Raw line
            ]
            
            all_text = []
            for config in configs:
                try:
                    text = pytesseract.image_to_string(image, config=config)
                    if text.strip():
                        all_text.append(text.strip())
                except:
                    continue
            
            # Combine and clean the text
            combined_text = "\n".join(all_text)
            cleaned_text = self.clean_extracted_text(combined_text)
            
            return {
                "text": cleaned_text,
                "raw_text": combined_text,
                "success": True
            }
            
        except Exception as e:
            return {"error": f"OCR extraction failed: {e}"}
    
    def clean_extracted_text(self, text):
        """Clean and improve extracted text."""
        if not text:
            return ""
        
        # Remove excessive whitespace
        text = re.sub(r'\n+', '\n', text)
        text = re.sub(r' +', ' ', text)
        
        # Fix common OCR errors
        replacements = {
            'O': '0',  # Common OCR mistake
            'l': '1',  # In price contexts
            '§': '$',  # Currency symbol confusion
        }
        
        # Apply replacements in price contexts
        lines = text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            # If line contains price-like patterns, apply OCR fixes
            if re.search(r'[\$£€¥₹]', line) or re.search(r'\d+[.,]\d+', line):
                for old, new in replacements.items():
                    line = line.replace(old, new)
            cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def create_pricing_prompt(self, text_content, website, country):
        """Create a prompt for Claude to extract pricing from text."""
        current_date = datetime.now().strftime('%Y-%m-%d')
        
        # Site-specific guidance
        site_guidance = {
            "disney": f"""
Disney+ plans vary by market but commonly include:
- Basic/With Ads: Lower price tier with advertisements
- Standard: Ad-free with standard features  
- Premium: Highest tier with 4K, downloads, multiple streams
- Bundle options: Disney+ with Hulu, ESPN+ (in some markets)

Extract only what's clearly mentioned in the text.
""",
            "netflix": f"""
Netflix typically offers 2-4 tiers:
- Basic/Standard with ads: Lower price with advertisements
- Standard: HD streaming
- Premium: 4K streaming, multiple screens
Extract only what's clearly mentioned in the text.
""",
            "spotify": f"""
Spotify commonly offers:
- Free: Ad-supported (usually not in pricing pages)
- Premium Individual: Single user, ad-free
- Premium Family: Multiple accounts
- Premium Student: Discounted rate
Extract only what's clearly mentioned in the text.
"""
        }
        
        guidance = site_guidance.get(website.lower(), "Extract pricing information for this subscription service.")
        
        return f"""
You are a pricing data extraction expert. Extract structured pricing information from this text content extracted from a screenshot of {website}'s pricing page for {country}.

{guidance}

CRITICAL INSTRUCTIONS:
1. Extract only pricing information that is clearly stated in the text
2. Look for plan names, prices, currencies, and features
3. Handle OCR errors gracefully - if a price looks wrong, note it
4. Translate any non-English content to English
5. Be conservative - if something is unclear, mark it as null

TEXT CONTENT TO ANALYZE:
{text_content}

For each pricing plan/tier found in the text, extract:
- Plan name (exactly as shown, then in English if different)
- Duration (monthly/yearly/etc.)
- Price (numeric value)
- Currency (symbol or code)
- Trial period (if mentioned)
- Features listed

Return the data as a structured JSON object following this EXACT format:
{{
  "website": "{website}",
  "country": "{country}",
  "timestamp": "{current_date}",
  "processing_method": "text_only",
  "extraction_notes": "Brief note about what was found in the text",
  "plans": [
    {{
      "name": "Plan Name (in English)",
      "duration": "monthly/yearly",
      "price": 0.00,
      "currency": "USD",
      "trial": "Trial description (in English)" or null,
      "features": ["Feature 1", "Feature 2", ...]
    }}
  ],
  "text_quality": "high/medium/low",
  "ocr_issues": ["Any OCR issues noted"]
}}

IMPORTANT: 
- Only extract information you can clearly identify in the text
- For unclear prices or garbled text, use null values
- Note any OCR issues you observe
- Translate all content to English
- If no pricing plans are found, return an empty plans array

Extract the pricing data now:
"""
    
    def call_claude_api(self, prompt):
        """Call Claude API with the text prompt."""
        if not self.api_key:
            return {"error": "ANTHROPIC_API_KEY not found"}
        
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        data = {
            "model": "claude-3-haiku-20240307",
            "max_tokens": 2000,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        }
        
        try:
            response = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers=headers,
                json=data,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                content = result["content"][0]["text"]
                
                # Try to parse JSON from the response
                try:
                    # Extract JSON from the response
                    json_match = re.search(r'\{.*\}', content, re.DOTALL)
                    if json_match:
                        json_text = json_match.group()
                        return json.loads(json_text)
                    else:
                        return {"error": "No JSON found in Claude response", "raw_response": content}
                except json.JSONDecodeError as e:
                    return {"error": f"Failed to parse JSON: {e}", "raw_response": content}
            else:
                return {"error": f"API request failed: {response.status_code} - {response.text}"}
                
        except Exception as e:
            return {"error": f"API call failed: {e}"}
    
    def process_with_text(self, image_path, website, country, debug=False):
        """Main processing function: OCR → text → Claude."""
        if debug:
            print(f"Processing {image_path} for {website} {country}")
        
        # Step 1: Extract text using OCR
        if debug:
            print("  1. Running OCR...")
        
        ocr_result = self.extract_text_from_image(image_path)
        
        if "error" in ocr_result:
            return ocr_result
        
        extracted_text = ocr_result.get("text", "")
        if not extracted_text.strip():
            return {"error": "No text extracted from image"}
        
        if debug:
            print(f"     Extracted {len(extracted_text)} characters")
            print(f"     Text preview: {extracted_text[:100]}...")
        
        # Step 2: Create prompt for Claude
        if debug:
            print("  2. Creating prompt...")
        
        prompt = self.create_pricing_prompt(extracted_text, website, country)
        
        # Step 3: Call Claude API
        if debug:
            print("  3. Calling Claude API...")
        
        result = self.call_claude_api(prompt)
        
        if "error" in result:
            return result
        
        # Step 4: Add processing metadata
        result["processing"] = {
            "method": "text_only",
            "ocr_text_length": len(extracted_text),
            "timestamp": datetime.now().isoformat(),
            "cost_estimate": 0.015
        }
        
        if debug:
            plans_count = len(result.get("plans", []))
            print(f"  4. Success! Extracted {plans_count} plans")
        
        return result

def main():
    """Test the TextBasedProcessor."""
    print("Text-Based Processor Test")
    print("=" * 30)
    
    processor = TextBasedProcessor()
    
    if not processor.ocr_available:
        print("❌ OCR not available. Please install tesseract:")
        print("   Mac: brew install tesseract")
        print("   Ubuntu: apt install tesseract-ocr")
        return
    
    # Test with a sample file
    test_file = input("Enter path to a screenshot file to test: ").strip()
    if not os.path.exists(test_file):
        print("File not found!")
        return
    
    website = input("Enter website name (e.g., disney, netflix, spotify): ").strip()
    country = input("Enter country code (e.g., US, UK, CA): ").strip()
    
    print(f"\nProcessing {test_file}...")
    result = processor.process_with_text(test_file, website, country, debug=True)
    
    if "error" in result:
        print(f"❌ Error: {result['error']}")
    else:
        print(f"✅ Success!")
        print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()