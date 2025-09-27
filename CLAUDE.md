# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Environment Setup

Install dependencies:
```bash
pip install -r requirements.txt
```

Set up environment variables in `.env`:
```bash
ANTHROPIC_API_KEY=your_key_here
MONGODB_URI=mongodb+srv://username:password@cluster.mongodb.net/pricing_db
```

## Core Architecture

This is a pricing data extraction system that processes screenshots of subscription service pricing pages using two approaches:

### Text-Based Processing (Recommended)
- Uses OCR to extract text from screenshots
- Processes extracted text with Claude API for pricing extraction
- Much cheaper (~$0.015 per request vs ~$0.10 for image processing)
- More accurate for pricing extraction

**Key Components:**
- `text_based_processor.py`: Core text processing logic with OCR → Claude workflow
- `text_batch_processor.py`: Batch processing for multiple screenshots using text approach

### Legacy Image Processing
- Directly sends screenshots to Claude vision API
- More expensive but can handle complex visual layouts

### Data Management & Quality Control
- `config.json`: Website configurations and target URLs with 40+ subscription services
- `utils.py`: Image optimization and text cleaning utilities
- `clean_pricing_data.py`: Data normalization with plan name standardization (Netflix, Spotify, etc.)
- `import_to_mongodb.py`: Basic MongoDB import functionality
- `quality_aware_db_import.py`: Quality-filtered imports (HIGH/MEDIUM/LOW tiers)
- `promote_to_production.py`: Production data promotion pipeline
- `check_collections.py`: Database collection monitoring and status checks
- `split_data.py`: Data partitioning utilities

## Common Commands

### Process Screenshots (Text-Based - Recommended)
```bash
# Process all screenshots in ./screenshots directory
python text_batch_processor.py

# Process specific website/country
python text_batch_processor.py --website spotify --country us

# Process with custom settings
python text_batch_processor.py --max-files 10 --delay 2.0

# Force reprocess existing files
python text_batch_processor.py --force-reprocess
```

### Test Single Screenshot
```bash
python text_based_processor.py
```

### Data Management Workflow
```bash
# Clean and normalize existing data
python clean_pricing_data.py --analyze              # Analyze variations
python clean_pricing_data.py --clean                # Preview changes (dry run)
python clean_pricing_data.py --clean --execute      # Apply normalization

# Import data to MongoDB
python import_to_mongodb.py                         # Basic import
python quality_aware_db_import.py                   # Quality-filtered import

# Promote to production
python promote_to_production.py                     # Move cleaned data to production collection

# Database utilities
python check_collections.py                         # Check collection status
python split_data.py                                # Split data sets if needed
```

## File Structure

- **Screenshots**: Stored in `./screenshots/` with format `website_country_timestamp.png`
- **Results**: JSON output saved to `./results/` with format `website_country_text_processed_timestamp.json`
- **Archives**: Older results in `./results_archive/` and `./results_vault/`

## Processing Flow

1. **Screenshot Capture**: Pricing pages captured as PNG files (external process)
2. **OCR Extraction**: Text extracted using Tesseract OCR with multiple PSM modes
3. **Text Processing**: Extracted text cleaned and sent to Claude API with service-specific prompts
4. **Data Extraction**: Claude returns structured JSON with plans, prices, currencies, features
5. **Quality Assessment**: Results validated and assigned quality tiers (HIGH/MEDIUM/LOW)
6. **Data Normalization**: Plan names standardized using predefined mappings
7. **Database Import**: Clean data imported to MongoDB staging and production collections
8. **Archive Management**: Results stored in versioned directories for historical tracking

## Prerequisites

- **Tesseract OCR**: Required for text extraction
  - Mac: `brew install tesseract`
  - Ubuntu: `apt install tesseract-ocr`
- **Python 3.9+**: Virtual environment recommended (`venv/` directory)
- **Anthropic API Key**: For Claude API access (set in `.env`)
- **MongoDB Atlas**: For data storage (connection string in `.env`)

## Data Quality System

The system uses a 3-tier quality assessment:

- **HIGH**: Complete pricing data with all required fields, validated formatting
- **MEDIUM**: Most fields present, minor formatting issues or missing features
- **LOW**: Incomplete data, OCR errors, or significant missing information

Quality-aware import allows filtering by minimum quality threshold to ensure production data meets standards.

## Data Normalization Progress (2025-09-16)

### ✅ COMPLETED WORK:

#### 1. Data Quality Analysis
- **Analyzed 131 documents** in `pricing_data` collection
- **Identified key issues:**
  - Duplicate services: `YOUTUBE PREMIUM` vs `YOUTUBE` (consolidated)
  - Plan name explosion: Disney+ had 35 plan variations → normalized to core tiers
  - Billing period confusion: "Individual (Annual)" mixed temporal data into plan names
- **Country coverage gaps:** 25 services with only US data vs 8 services with 13+ countries

#### 2. Normalization Rules Applied
- **Service consolidation:** `YOUTUBE PREMIUM` → `YOUTUBE`
- **Plan name standardization:**
  - Disney+: `Disney+ Basic` → `Basic`, `Disney+ Premium` → `Premium`
  - YouTube: `Premium Lite` → `Lite`, `Individual Annual` → `Individual` + billing_period
  - Audible: **Preserved credits** - `Premium Plus Annual 24 credits` → `Premium Plus 24 Credits`
  - Spotify: **Preserved Audiobooks Access** as distinct plan (not merged with Individual)
- **Billing period extraction:** Moved temporal data from plan names to separate `billing_period` field
- **Quality scoring:** Added 0-100 quality assessment to all documents

#### 3. Normalization Results
- **All 131 documents successfully normalized**
- **Average quality score: 87.8/100**
- **85.5% of documents (112/131) score 70+ quality**
- **79 documents identified as ready for production promotion**

#### 4. Production Readiness Analysis
**Ready for immediate promotion (79 documents):**
- **Major services (complete multi-country coverage):**
  - YouTube: 14 countries (includes consolidated YOUTUBE PREMIUM)
  - Spotify: 13 countries (Audiobooks Access preserved)
  - Audible: 13 countries (credit info preserved)
  - Netflix: 12 countries
  - Disney Plus: 11 countries (normalized from 35 plan variations)
  - Zwift: 2 countries

- **High-quality single-country services (14 services):**
  - 1Password, Adobe, Apple Music, Dropbox, Google Workspace, Headspace, LastPass, Microsoft 365, Peacock, Peloton, Sketch, Strava, Tidal, TrainerRoad

**Potential CSV product expansion:** 79 → 158 documents (100% increase)

### 🔧 NEW TOOLS CREATED:

1. **`analyze_data_quality.py`** - Analyzes quality issues, duplicates, plan explosion
2. **`normalize_pricing_data.py`** - Comprehensive normalization with service consolidation, plan standardization, billing extraction
3. **`production_promotion_strategy.py`** - Identifies production-ready data with quality thresholds
4. **`detailed_normalization_preview.py`** - Shows exact before/after changes for review
5. **`test_updated_rules.py`** - Tests specific normalization rules (Audible credits, Spotify plans)

### 📋 NEXT STEPS (TODO):

#### Immediate Actions:
1. **Review normalized data** - Verify normalization quality meets business requirements
2. **Promote to production** - Move 79 high-quality documents to `pricing_data_production`
3. **Update CSV generation** - Ensure CSV export uses new normalized structure with billing_period field
4. **Test CSV product** - Validate customer-facing CSV with normalized data

#### Data Expansion Priorities:
1. **Fix completeness issues** for services marked "NEEDS WORK":
   - Anthropic (13 countries) - completeness issues
   - Figma (14 countries) - completeness issues
   - OpenAI (13 countries) - completeness issues
2. **Expand country coverage** for single-country services:
   - Priority: Adobe, Google Workspace, Microsoft 365 (high business value)
   - Target countries: UK, AU, CA, DE, FR for major services
3. **Quality improvement** for low-scoring services:
   - Grammarly, Masterclass, Canva (need data quality fixes)

#### Production Pipeline:
1. **Set up automated quality monitoring** for new data
2. **Establish promotion criteria** (minimum quality score, country count)
3. **Create data validation pipeline** for new pricing screenshots
4. **Monitor production CSV sales impact** after expansion

### 💡 KEY INSIGHTS:
- **Service consolidation** resolved major duplicate issues
- **Plan name standardization** made data much more sellable
- **Billing period extraction** cleanly separated temporal from plan data
- **Quality scoring** provides objective promotion criteria
- **Country coverage analysis** identifies expansion opportunities
- **100% potential expansion** of CSV product significantly increases revenue potential