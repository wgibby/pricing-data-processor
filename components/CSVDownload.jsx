// components/CSVDownload.jsx
import { useState } from 'react';

export default function CSVDownload() {
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState(null);

  const handleDownload = async () => {
    setIsGenerating(true);
    setError(null);

    try {
      const response = await fetch('/api/generate-csv');

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || 'CSV generation failed');
      }

      // Get the CSV content as blob
      const blob = await response.blob();

      // Extract filename from Content-Disposition header
      const contentDisposition = response.headers.get('Content-Disposition');
      let filename = 'stratdesk-pricing-intelligence.csv';

      if (contentDisposition) {
        const filenameMatch = contentDisposition.match(/filename="(.+)"/);
        if (filenameMatch) {
          filename = filenameMatch[1];
        }
      }

      // Create download link
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();

      // Cleanup
      window.URL.revokeObjectURL(url);
      document.body.removeChild(link);

    } catch (error) {
      setError(error.message);
      console.error('CSV download error:', error);
    } finally {
      setIsGenerating(false);
    }
  };

  return (
    <div className="csv-download-container">
      <div className="card">
        <h2>💎 Stratdesk Pricing Intelligence</h2>
        <p>Professional CSV export of subscription pricing data</p>

        <div className="stats">
          <div className="stat">
            <strong>6</strong> Companies
          </div>
          <div className="stat">
            <strong>13</strong> Countries
          </div>
          <div className="stat">
            <strong>$100</strong> Value
          </div>
        </div>

        <button
          onClick={handleDownload}
          disabled={isGenerating}
          className="download-btn"
        >
          {isGenerating ? (
            <>⏳ Generating CSV...</>
          ) : (
            <>📊 Download CSV Report</>
          )}
        </button>

        {error && (
          <div className="error">
            ❌ Error: {error}
          </div>
        )}

        <div className="features">
          <h3>Included Data:</h3>
          <ul>
            <li>✅ Spotify, Anthropic, OpenAI, YouTube, Figma, Audible</li>
            <li>✅ 13 countries with local currency formatting</li>
            <li>✅ Plan features and trial information</li>
            <li>✅ Professional CSV format ready for analysis</li>
          </ul>
        </div>
      </div>

      <style jsx>{`
        .csv-download-container {
          max-width: 600px;
          margin: 2rem auto;
          padding: 1rem;
        }

        .card {
          background: white;
          border-radius: 12px;
          box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
          padding: 2rem;
          text-align: center;
        }

        h2 {
          color: #333;
          margin-bottom: 0.5rem;
        }

        .stats {
          display: flex;
          justify-content: space-around;
          margin: 1.5rem 0;
          padding: 1rem;
          background: #f8f9fa;
          border-radius: 8px;
        }

        .stat {
          text-align: center;
        }

        .stat strong {
          display: block;
          font-size: 1.5rem;
          color: #2563eb;
        }

        .download-btn {
          background: linear-gradient(135deg, #2563eb, #3b82f6);
          color: white;
          border: none;
          padding: 1rem 2rem;
          border-radius: 8px;
          font-size: 1.1rem;
          font-weight: 600;
          cursor: pointer;
          margin: 1rem 0;
          transition: transform 0.2s;
        }

        .download-btn:hover:not(:disabled) {
          transform: translateY(-1px);
        }

        .download-btn:disabled {
          opacity: 0.7;
          cursor: not-allowed;
        }

        .error {
          background: #fef2f2;
          color: #dc2626;
          padding: 1rem;
          border-radius: 8px;
          margin: 1rem 0;
        }

        .features {
          text-align: left;
          margin-top: 2rem;
          padding-top: 1rem;
          border-top: 1px solid #e5e7eb;
        }

        .features h3 {
          color: #374151;
          margin-bottom: 1rem;
        }

        .features ul {
          list-style: none;
          padding: 0;
        }

        .features li {
          padding: 0.5rem 0;
          color: #6b7280;
        }
      `}</style>
    </div>
  );
}