import Upload from "../components/upload";

export default function Home() {
  return (
    <>
      <header>
        <div className="brand"><span>₦</span>Naira Ledger</div>
        <div className="currency">NGN · Nigeria</div>
      </header>
      <main>
        <section className="intro">
          <div className="eyebrow">Statement analyser</div>
          <h1>Make sense of<br />your <em>spending.</em></h1>
          <p>Import your bank statement to organise payments by category and spot unusual activity.</p>
          <svg className="chart" viewBox="0 0 420 110" aria-hidden="true">
            <defs>
              <linearGradient id="shade" x2="0" y2="1">
                <stop stopColor="#1b9372" stopOpacity=".22"/>
                <stop offset="1" stopColor="#1b9372" stopOpacity="0"/>
              </linearGradient>
            </defs>
            <path d="M0 25H420M0 60H420M0 95H420" stroke="#bed6ce" strokeDasharray="3 6"/>
            <path d="M0 92L42 78 80 84 120 50 160 64 200 43 242 70 288 38 329 48 400 12V110H0Z" fill="url(#shade)"/>
            <path d="M0 92L42 78 80 84 120 50 160 64 200 43 242 70 288 38 329 48 400 12" stroke="#12775b" strokeWidth="3" strokeLinejoin="round" fill="none"/>
            <circle cx="400" cy="12" r="10" fill="#b6e8ca"/><circle cx="400" cy="12" r="5" fill="#12775b"/>
          </svg>
        </section>
        <Upload />
      </main>
      <footer><strong>Before uploading</strong> Choose a CSV or a PDF with selectable text and transaction columns. For locked PDFs, enter the opening password when prompted. For scanned statements, export a CSV from your bank.</footer>
    </>
  );
}
