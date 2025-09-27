// pages/api/generate-csv.js
import { MongoClient } from 'mongodb';

const MONGODB_URI = process.env.MONGODB_URI;
const COUNTRIES = ['US', 'UK', 'CA', 'AU', 'DE', 'FR', 'ES', 'IT', 'NL', 'SE', 'NO', 'DK', 'JP'];

// Plan name normalization rules
const PLAN_NORMALIZATIONS = {
  // Remove billing period indicators
  'annual': ['annual', '(annual)', 'yearly', '(yearly)', 'year', '(year)'],
  'monthly': ['monthly', '(monthly)', 'month', '(month)'],

  // Remove premium prefixes for common plans
  'individual': ['premium individual', 'individual premium'],
  'family': ['premium family', 'family premium'],
  'student': ['premium student', 'student premium'],
  'duo': ['premium duo', 'duo premium'],
  'plus': ['premium plus', 'plus premium'],
  'pro': ['premium pro', 'pro premium']
};

function normalizePlanName(planName) {
  if (!planName) return { normalizedName: '', duration: 'Monthly' };

  let normalized = planName.toLowerCase().trim();
  let duration = 'Monthly'; // default

  // Extract duration information
  const annualIndicators = PLAN_NORMALIZATIONS.annual;
  const monthlyIndicators = PLAN_NORMALIZATIONS.monthly;

  // Check for annual indicators
  for (const indicator of annualIndicators) {
    if (normalized.includes(indicator)) {
      duration = 'Annual';
      normalized = normalized.replace(new RegExp(indicator, 'gi'), '').trim();
      break;
    }
  }

  // Check for monthly indicators (less common but explicit)
  for (const indicator of monthlyIndicators) {
    if (normalized.includes(indicator)) {
      duration = 'Monthly';
      normalized = normalized.replace(new RegExp(indicator, 'gi'), '').trim();
      break;
    }
  }

  // Clean up extra spaces and normalize common plan names
  normalized = normalized.replace(/\s+/g, ' ').trim();

  // Apply plan name normalizations
  for (const [canonical, variations] of Object.entries(PLAN_NORMALIZATIONS)) {
    if (canonical === 'annual' || canonical === 'monthly') continue;

    for (const variation of variations) {
      if (normalized === variation) {
        normalized = canonical;
        break;
      }
    }
  }

  // Capitalize first letter of each word
  const normalizedName = normalized
    .split(' ')
    .map(word => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');

  return { normalizedName, duration };
}

// Currency symbol mappings
const CURRENCY_SYMBOLS = {
  'USD': '$',
  'GBP': '£',
  'CAD': 'C$',
  'AUD': 'A$',
  'EUR': '€',
  'JPY': '¥',
  'SEK': 'kr',
  'NOK': 'kr',
  'DKK': 'kr'
};

// Country to currency mappings
const COUNTRY_CURRENCIES = {
  'US': 'USD',
  'UK': 'GBP',
  'CA': 'CAD',
  'AU': 'AUD',
  'DE': 'EUR',
  'FR': 'EUR',
  'ES': 'EUR',
  'IT': 'EUR',
  'NL': 'EUR',
  'SE': 'SEK',
  'NO': 'NOK',
  'DK': 'DKK',
  'JP': 'JPY'
};

function formatPrice(price, currency) {
  if (!price || price === null || price === 0) {
    return '';
  }

  // Ensure price is a number
  const numPrice = parseFloat(price);
  if (isNaN(numPrice)) {
    return '';
  }

  const symbol = CURRENCY_SYMBOLS[currency] || currency;

  // Special formatting for JPY (no decimals)
  if (currency === 'JPY') {
    return `${symbol}${Math.round(numPrice)}`;
  }

  // Special formatting for Nordic currencies (kr after amount)
  if (['SEK', 'NOK', 'DKK'].includes(currency)) {
    return `${numPrice.toFixed(2)} ${symbol}`;
  }

  return `${symbol}${numPrice.toFixed(2)}`;
}

function formatTrial(trial) {
  if (!trial || trial === 'null' || trial === null) {
    return 'None';
  }
  return trial;
}

function formatFeatures(features) {
  if (!features || !Array.isArray(features) || features.length === 0) {
    return '';
  }
  return features.join('; ');
}

async function queryProductionData() {
  const client = new MongoClient(MONGODB_URI);

  try {
    await client.connect();
    const db = client.db('pricing_db');
    const collection = db.collection('pricing_data_production');

    // Query all production documents
    const documents = await collection.find({}).toArray();

    console.log(`Found ${documents.length} production documents`);

    return documents;
  } finally {
    await client.close();
  }
}

function transformDataToCSV(documents) {
  // Create a data structure to organize by company, plan, and duration
  const planData = new Map();

  // Process each document
  documents.forEach(doc => {
    const website = doc.website;
    const country = doc.country?.toUpperCase();

    if (!COUNTRIES.includes(country)) {
      console.warn(`Skipping unknown country: ${country}`);
      return;
    }

    if (!doc.plans || !Array.isArray(doc.plans)) {
      console.warn(`No plans found for ${website} ${country}`);
      return;
    }

    doc.plans.forEach(plan => {
      // Normalize plan name and extract duration
      const { normalizedName, duration } = normalizePlanName(plan.name);

      if (!normalizedName) {
        console.warn(`Skipping plan with empty name: ${plan.name} for ${website} ${country}`);
        return;
      }

      // Create unique key with company, normalized plan name, and duration
      const planKey = `${website}|${normalizedName}|${duration}`;

      if (!planData.has(planKey)) {
        planData.set(planKey, {
          company: website,
          plan: normalizedName,
          duration: duration,
          features: formatFeatures(plan.features),
          trial: formatTrial(plan.trial),
          prices: {}
        });
      }

      const planInfo = planData.get(planKey);
      const expectedCurrency = COUNTRY_CURRENCIES[country];
      const actualCurrency = plan.currency || expectedCurrency;

      // If we already have a price for this country, prefer non-empty values
      const existingPrice = planInfo.prices[country];
      const newPrice = formatPrice(plan.price, actualCurrency);

      if (!existingPrice || (newPrice && !existingPrice)) {
        planInfo.prices[country] = newPrice;
      }

      // Merge features if we have new ones and existing are empty/different
      const newFeatures = formatFeatures(plan.features);
      if (newFeatures && (!planInfo.features || planInfo.features.length < newFeatures.length)) {
        planInfo.features = newFeatures;
      }

      // Update trial info if we have better info
      const newTrial = formatTrial(plan.trial);
      if (newTrial !== 'None' && planInfo.trial === 'None') {
        planInfo.trial = newTrial;
      }
    });
  });

  // Convert to CSV rows
  const csvRows = [];

  // Header with Duration column (keeping Features in the schema but removing from CSV temporarily)
  const header = ['Company', 'Plan', 'Duration', 'Trial', ...COUNTRIES];
  csvRows.push(header);

  // Data rows - sort by company, then plan, then duration
  const sortedPlans = Array.from(planData.values()).sort((a, b) => {
    if (a.company !== b.company) return a.company.localeCompare(b.company);
    if (a.plan !== b.plan) return a.plan.localeCompare(b.plan);
    return a.duration.localeCompare(b.duration);
  });

  sortedPlans.forEach(planInfo => {
    const row = [
      planInfo.company,
      planInfo.plan,
      planInfo.duration,
      planInfo.trial,
      ...COUNTRIES.map(country => planInfo.prices[country] || '')
    ];
    csvRows.push(row);
  });

  // Convert to CSV string
  return csvRows.map(row => row.join(',')).join('\n');
}

export default async function handler(req, res) {
  if (req.method !== 'GET') {
    return res.status(405).json({ error: 'Method not allowed' });
  }

  try {
    console.log('Starting CSV generation...');

    // Verify MongoDB connection
    if (!MONGODB_URI) {
      throw new Error('MONGODB_URI environment variable not configured');
    }

    // Query production data
    const documents = await queryProductionData();

    if (documents.length === 0) {
      return res.status(404).json({ error: 'No production data found' });
    }

    // Transform to CSV
    const csvContent = transformDataToCSV(documents);

    // Generate filename with timestamp
    const timestamp = new Date().toISOString().split('T')[0];
    const filename = `stratdesk-pricing-intelligence-${timestamp}.csv`;

    // Set headers for CSV download
    res.setHeader('Content-Type', 'text/csv');
    res.setHeader('Content-Disposition', `attachment; filename="${filename}"`);
    res.setHeader('Cache-Control', 'no-cache');

    console.log(`Generated CSV with ${csvContent.split('\n').length - 1} data rows`);

    return res.status(200).send(csvContent);

  } catch (error) {
    console.error('CSV generation error:', error);
    return res.status(500).json({
      error: 'CSV generation failed',
      details: error.message
    });
  }
}