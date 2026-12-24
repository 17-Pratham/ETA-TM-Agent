import sbdLogo from '../../assets/branding/sbd-logo.png'
import yashLogo from '../../assets/branding/yash-technologies-supplied.png'
import portImage from '../../assets/images/inbound-port.jpg'
import plannerImage from '../../assets/images/logistics-planner.png'

const capabilities = [
  { title: 'Predict arrival', description: 'Get an updated view of expected shipment arrivals.', icon: <><rect x="4" y="6" width="24" height="22" rx="3" /><path d="M4 12h24M10 3v6M22 3v6M10 17h2m4 0h2m4 0h2m-14 5h2m4 0h2" /></> },
  { title: 'Understand impact', description: 'See how potential delays affect your inbound plans.', icon: <path d="m16 3 13 7-13 7L3 10l13-7Zm-13 13 13 7 13-7M3 22l13 7 13-7" /> },
  { title: 'Explore recovery', description: 'Evaluate practical options to keep supply moving.', icon: <path d="M16 28V16M16 16 6 6M16 16 26 6M6 12V6h6M20 6h6v6" /> },
]

const steps = [
  ['Investigate', 'Review shipment progress and available transportation evidence.'],
  ['Assess', 'Understand potential effects on production and customer commitments.'],
  ['Recommend', 'Compare recovery options for a planner to review.'],
]

const sources = [
  ['SAP ECC', 'Orders and materials'],
  ['SAP Event Management', 'Shipment events'],
  ['JDA', 'Planning data'],
  ['Freight forwarders', 'Carrier updates'],
]

export default function LandingPage() {

  return (
    <>
      <header className="site-header">
        <nav className="navigation" aria-label="Main navigation">
          <div className="brand">
            <img src={sbdLogo} alt="Stanley Black & Decker" />
            <img className="yash-logo" src={yashLogo} alt="YASH Technologies" />
          </div>
          <span className="divider" aria-hidden="true" />
          <span className="site-title">Smart Inbound Intelligence</span>
          <div className="nav-links">
            <a href="#how">How it works</a>
            <a href="#sources">Data sources</a>
          </div>
          <div className="profile" aria-label="Example user: Pratham Ghare">
            <span className="avatar" aria-hidden="true">PG</span>
            <span>Pratham Ghare</span>
          </div>
        </nav>
      </header>
      <main className="wrap">
        <section className="hero" aria-labelledby="hero-title">
          <div className="hero-copy">
            <h1 id="hero-title">Know what?s delayed.<br />Know what to do next.</h1>
            <div className="bar" aria-hidden="true" />
            <p>Track inbound shipments, anticipate disruptions and explore the best way forward.</p>
            <div className="actions">
              <a className="btn primary" href="#shipments">View active shipments <span aria-hidden="true">→</span></a>
              <a className="btn secondary" href="#how">How it works</a>
            </div>
          </div>
          <img className="hero-photo" src={portImage} alt="Container ship and truck at an inbound port" />
        </section>
        <section className="capabilities" aria-label="Proposed capabilities">
          {capabilities.map((item) => <article className="capability" key={item.title}>
            <span className="icon" aria-hidden="true"><svg viewBox="0 0 32 32">{item.icon}</svg></span>
            <div><h2>{item.title}</h2><p>{item.description}</p></div>
          </article>)}
        </section>
        <section id="how" className="details" aria-labelledby="how-title">
          <div className="details-image"><img src={plannerImage} alt="Logistics planner reviewing a transport map on a screen in a warehouse" /></div>
          <div className="details-content">
            <span className="eyebrow">How it works</span>
            <h2 id="how-title">From signals to smarter decisions.</h2>
            <p>Turn shipment updates into clear guidance for inbound supply. Understand potential risks and compare practical next steps.</p>
            <div className="steps">{steps.map(([title, description], index) => <article key={title}>
              <span className="step-icon" aria-hidden="true"><svg viewBox="0 0 24 24">{index === 0 ? <><circle cx="10" cy="10" r="6" /><path d="m15 15 5 5" /></> : index === 1 ? <><path d="M4 20h16M6 17v-5m6 5V5m6 12V9" /><path d="m4 8 6-4 4 3 6-4" /></> : <><path d="M12 20V5m0 0L7 10m5-5 5 5" /><path d="M5 20h14" /></>}</svg></span>
              <div><h3>{title}</h3><p>{description}</p></div>
            </article>)}</div>
          </div>
        </section>
        <section className="sources" id="sources" aria-labelledby="sources-title">
          <span className="eyebrow">Transportation information</span>
          <h2 id="sources-title">One view of the journey.</h2>
          <p>The proposed solution brings together shipment and planning information to support a clearer investigation.</p>
          <div className="flow" aria-label="Proposed information flow from data sources to shipment intelligence and a destination">
            <div className="flow-sources">
              <h3>Proposed data sources</h3>
              <ul className="source-grid">{sources.map(([title, description]) => <li className="source" key={title}><strong>{title}</strong><span>{description}</span></li>)}</ul>
            </div>
            <div className="flow-connector" aria-hidden="true"><span>→</span></div>
            <div className="flow-hub">
              <span className="hub-icon" aria-hidden="true"><svg viewBox="0 0 32 32"><circle cx="16" cy="16" r="5" /><circle cx="6" cy="7" r="2" /><circle cx="26" cy="7" r="2" /><circle cx="6" cy="25" r="2" /><circle cx="26" cy="25" r="2" /><path d="m8 9 4 4m8 0 4-4M8 23l4-4m8 0 4 4" /></svg></span>
              <strong>Shipment intelligence</strong>
              <span>Bring information together</span>
            </div>
            <div className="flow-connector" aria-hidden="true"><span>→</span></div>
            <div className="flow-destination">
              <span className="destination-icon" aria-hidden="true"><svg viewBox="0 0 32 32"><path d="M4 14 16 6l12 8v13H4V14Zm5 13V16h14v11M12 20h8m-8 4h8" /></svg></span>
              <strong>Destination</strong>
              <span>Inbound journey</span>
            </div>
          </div>
          <p>Proposed data sources; availability and integrations are subject to confirmation.</p>
        </section>
      </main>
      <footer><div className="wrap">Concept preview ? Illustrative content ? Final scope subject to functional specification</div></footer>
    </>
  )
}
