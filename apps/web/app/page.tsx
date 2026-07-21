import Link from "next/link";

export default function Home() {
  return <main className="hero" id="main">
    <section className="heroCard">
      <div className="heroCopy">
        <div className="eyebrow">Public data, with evidence</div>
        <h1>Ask civic questions without losing the source of truth.</h1>
        <p className="muted">Connect public portals, preserve immutable lineage, search across structured and unstructured records, and produce grounded answers with claim-level citations.</p>
        <div className="toolbar"><Link className="button" href="/api/auth/login">Sign in securely</Link><a className="button secondary" href="#capabilities">Explore capabilities</a></div>
        <div id="capabilities" className="grid grid2" style={{marginTop:"2rem"}}>
          <div><strong>Source-neutral ingestion</strong><p className="muted">CKAN, Socrata, ArcGIS, CSV, JSON, and governed REST.</p></div>
          <div><strong>Auditable AI</strong><p className="muted">Authorized evidence, bounded tools, verified citations, and cost controls.</p></div>
        </div>
      </div>
      <aside className="loginPanel">
        <div className="logo"><span className="logoMark">OC</span> OpenCivic AI</div>
        <h2>Production workspace</h2>
        <p>Authentication is delegated to Amazon Cognito in deployed environments. Local development uses an isolated token flow.</p>
        <Link className="button" href="/api/auth/login">Continue</Link>
      </aside>
    </section>
  </main>;
}
