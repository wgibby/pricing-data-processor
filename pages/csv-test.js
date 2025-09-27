// pages/csv-test.js
import CSVDownload from '../components/CSVDownload';

export default function CSVTestPage() {
  return (
    <div>
      <head>
        <title>Stratdesk CSV Generation Test</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </head>

      <main>
        <CSVDownload />
      </main>

      <style jsx global>{`
        body {
          font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
          margin: 0;
          padding: 0;
          background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
          min-height: 100vh;
        }

        * {
          box-sizing: border-box;
        }
      `}</style>
    </div>
  );
}