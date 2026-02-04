'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useState } from 'react';
import ThemeToggle from './ThemeToggle';

export default function Navbar() {
    const pathname = usePathname();
    const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

    return (
        <nav className="nav container">
            <Link href="/" className="logo">
                <span style={{ color: 'var(--accent-primary)' }}>Invite</span>Automator
            </Link>

            {/* Desktop Navigation */}
            <div className="hide-mobile" style={{ display: 'flex', alignItems: 'center', gap: '32px' }}>
                <div style={{ display: 'flex', gap: '24px' }}>
                    <NavLink href="/" active={pathname === '/'}>Home</NavLink>
                    <NavLink href="/upload" active={pathname === '/upload'}>Upload</NavLink>
                    <NavLink href="/dashboard" active={pathname === '/dashboard'}>Dashboard</NavLink>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <ThemeToggle />
                    <Link href="/upload" className="btn btn-primary" style={{ padding: '10px 20px', fontSize: '0.875rem' }}>
                        Get Started
                    </Link>
                </div>
            </div>

            {/* Mobile Navigation */}
            <div className="show-mobile" style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <ThemeToggle />
                <button
                    onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
                    style={{
                        background: 'none',
                        border: '1px solid var(--border-color)',
                        borderRadius: 'var(--radius-md)',
                        padding: '8px',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center'
                    }}
                    aria-label="Toggle menu"
                >
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        {mobileMenuOpen ? (
                            <path d="M18 6L6 18M6 6l12 12" strokeLinecap="round" strokeLinejoin="round" />
                        ) : (
                            <>
                                <line x1="3" y1="6" x2="21" y2="6" />
                                <line x1="3" y1="12" x2="21" y2="12" />
                                <line x1="3" y1="18" x2="21" y2="18" />
                            </>
                        )}
                    </svg>
                </button>
            </div>

            {/* Mobile Menu Dropdown */}
            {mobileMenuOpen && (
                <div
                    className="show-mobile"
                    style={{
                        position: 'absolute',
                        top: '100%',
                        left: 0,
                        right: 0,
                        background: 'var(--bg-primary)',
                        borderBottom: '1px solid var(--border-color)',
                        padding: '16px 24px',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '16px',
                        zIndex: 100
                    }}
                >
                    <MobileNavLink href="/" active={pathname === '/'} onClick={() => setMobileMenuOpen(false)}>Home</MobileNavLink>
                    <MobileNavLink href="/upload" active={pathname === '/upload'} onClick={() => setMobileMenuOpen(false)}>Upload</MobileNavLink>
                    <MobileNavLink href="/dashboard" active={pathname === '/dashboard'} onClick={() => setMobileMenuOpen(false)}>Dashboard</MobileNavLink>
                    <Link
                        href="/upload"
                        className="btn btn-primary"
                        style={{ textAlign: 'center', marginTop: '8px' }}
                        onClick={() => setMobileMenuOpen(false)}
                    >
                        Get Started
                    </Link>
                </div>
            )}
        </nav>
    );
}

function NavLink({ href, children, active }: { href: string; children: React.ReactNode; active: boolean }) {
    return (
        <Link
            href={href}
            style={{
                color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
                textDecoration: 'none',
                fontSize: '0.9375rem',
                fontWeight: active ? 500 : 400,
                transition: 'color 0.2s ease'
            }}
        >
            {children}
        </Link>
    );
}

function MobileNavLink({ href, children, active, onClick }: { href: string; children: React.ReactNode; active: boolean; onClick: () => void }) {
    return (
        <Link
            href={href}
            onClick={onClick}
            style={{
                color: active ? 'var(--text-primary)' : 'var(--text-secondary)',
                textDecoration: 'none',
                fontSize: '1rem',
                fontWeight: active ? 500 : 400,
                padding: '8px 0',
                borderBottom: '1px solid var(--border-color)'
            }}
        >
            {children}
        </Link>
    );
}
