import Navbar from '@/components/Navbar';
import Link from 'next/link';

export default function Home() {
  return (
    <main>
      <Navbar />

      {/* Hero Section */}
      <section className="container" style={{ paddingTop: '60px', paddingBottom: '60px' }}>
        <div style={{ maxWidth: '720px', margin: '0 auto', textAlign: 'center' }}>
          {/* Badge */}
          <div
            className="badge badge-pending animate-fade-in"
            style={{ marginBottom: '24px' }}
          >
            Save hours on post-event networking
          </div>

          {/* Headline */}
          <h1
            className="animate-fade-in"
            style={{
              fontSize: 'clamp(2rem, 5vw, 3.5rem)',
              fontWeight: 700,
              letterSpacing: '-0.03em',
              lineHeight: 1.1,
              marginBottom: '24px',
              animationDelay: '0.1s'
            }}
          >
            Automate your
            <span style={{ color: 'var(--accent-primary)' }}> LinkedIn </span>
            connections after every event
          </h1>

          {/* Subheadline */}
          <p
            className="animate-fade-in"
            style={{
              fontSize: 'clamp(1rem, 2.5vw, 1.25rem)',
              color: 'var(--text-secondary)',
              marginBottom: '40px',
              animationDelay: '0.2s',
              lineHeight: 1.7
            }}
          >
            Upload your attendee list, set your priorities, and let us handle the rest.
            Transform 1 hour of manual work into 2 minutes.
          </p>

          {/* CTAs */}
          <div
            className="animate-fade-in flex-col-mobile"
            style={{
              display: 'flex',
              gap: '16px',
              justifyContent: 'center',
              animationDelay: '0.3s'
            }}
          >
            <Link href="/upload" className="btn btn-primary" style={{ padding: '14px 32px' }}>
              Upload Attendee List
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                <path d="M3 8H13M13 8L9 4M13 8L9 12" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </Link>
            <Link href="/dashboard" className="btn btn-secondary" style={{ padding: '14px 32px' }}>
              View Demo
            </Link>
          </div>
        </div>
      </section>

      {/* Stats Section */}
      <section style={{ borderTop: '1px solid var(--border-color)', borderBottom: '1px solid var(--border-color)', padding: '48px 0' }}>
        <div className="container">
          <div className="grid-3" style={{ textAlign: 'center' }}>
            <div className="stat-card">
              <div className="stat-value">98%</div>
              <div className="stat-label">Time Saved</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">20/day</div>
              <div className="stat-label">Safe Connection Limit</div>
            </div>
            <div className="stat-card">
              <div className="stat-value">60%+</div>
              <div className="stat-label">Avg. Acceptance Rate</div>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="container" style={{ padding: '60px 0' }}>
        <h2 style={{ textAlign: 'center', marginBottom: '12px' }}>How It Works</h2>
        <p style={{ textAlign: 'center', color: 'var(--text-secondary)', marginBottom: '48px' }}>
          Three simple steps to automate your networking
        </p>

        <div className="grid-3">
          <StepCard
            number="01"
            title="Upload Your List"
            description="Drop your PDF or CSV attendee list from any event"
          />
          <StepCard
            number="02"
            title="Set Priorities"
            description="Tell us who matters most - by title, company, or keywords"
          />
          <StepCard
            number="03"
            title="Sit Back & Connect"
            description="We send personalized requests at safe limits (20/day)"
          />
        </div>
      </section>

      {/* Features */}
      <section style={{ background: 'var(--bg-accent)', padding: '60px 0' }}>
        <div className="container">
          <h2 style={{ textAlign: 'center', marginBottom: '12px' }}>Built for Professionals</h2>
          <p style={{ textAlign: 'center', color: 'var(--text-secondary)', marginBottom: '48px' }}>
            Everything you need for effective post-event networking
          </p>

          <div className="grid-2">
            <FeatureCard
              icon={<DocumentIcon />}
              title="Smart PDF Parsing"
              description="Automatically extract names, titles, and companies from any attendee list format"
            />
            <FeatureCard
              icon={<TargetIcon />}
              title="Priority Scoring"
              description="AI-powered ranking to connect with the most valuable contacts first"
            />
            <FeatureCard
              icon={<ShieldIcon />}
              title="Account Safe"
              description="Built-in rate limiting and human-like delays to protect your LinkedIn"
            />
            <FeatureCard
              icon={<ChartIcon />}
              title="Real-time Analytics"
              description="Track acceptance rates, responses, and ROI from every event"
            />
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="container" style={{ padding: '60px 0', textAlign: 'center' }}>
        <h2 style={{ marginBottom: '16px' }}>Ready to save hours on networking?</h2>
        <p style={{ color: 'var(--text-secondary)', marginBottom: '32px' }}>
          Start automating your post-event connections today.
        </p>
        <Link href="/upload" className="btn btn-primary" style={{ padding: '16px 40px', fontSize: '1rem' }}>
          Get Started Free
        </Link>
      </section>

      {/* Footer */}
      <footer style={{ borderTop: '1px solid var(--border-color)', padding: '24px 0' }}>
        <div className="container flex-between flex-col-mobile" style={{ gap: '16px' }}>
          <span style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>
            2026 Invite Automator
          </span>
          <div style={{ display: 'flex', gap: '24px' }}>
            <FooterLink href="#">Privacy</FooterLink>
            <FooterLink href="#">Terms</FooterLink>
            <FooterLink href="#">Contact</FooterLink>
          </div>
        </div>
      </footer>
    </main>
  );
}

function StepCard({ number, title, description }: { number: string; title: string; description: string }) {
  return (
    <div className="card" style={{ textAlign: 'center' }}>
      <div
        style={{
          fontSize: '2rem',
          fontWeight: 700,
          color: 'var(--accent-primary)',
          opacity: 0.2,
          marginBottom: '16px'
        }}
      >
        {number}
      </div>
      <h3 style={{ marginBottom: '8px' }}>{title}</h3>
      <p style={{ color: 'var(--text-secondary)', fontSize: '0.9375rem' }}>{description}</p>
    </div>
  );
}

function FeatureCard({ icon, title, description }: { icon: React.ReactNode; title: string; description: string }) {
  return (
    <div className="card" style={{ display: 'flex', gap: '16px', alignItems: 'flex-start' }}>
      <div className="feature-icon">
        {icon}
      </div>
      <div>
        <h3 style={{ marginBottom: '8px', fontSize: '1.125rem' }}>{title}</h3>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.9375rem' }}>{description}</p>
      </div>
    </div>
  );
}

function FooterLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a
      href={href}
      style={{
        color: 'var(--text-muted)',
        textDecoration: 'none',
        fontSize: '0.875rem',
        transition: 'color 0.2s ease'
      }}
    >
      {children}
    </a>
  );
}

// SVG Icons
function DocumentIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
      <polyline points="10 9 9 9 8 9" />
    </svg>
  );
}

function TargetIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <circle cx="12" cy="12" r="6" />
      <circle cx="12" cy="12" r="2" />
    </svg>
  );
}

function ShieldIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
      <polyline points="9 12 11 14 15 10" />
    </svg>
  );
}

function ChartIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="20" x2="18" y2="10" />
      <line x1="12" y1="20" x2="12" y2="4" />
      <line x1="6" y1="20" x2="6" y2="14" />
    </svg>
  );
}
