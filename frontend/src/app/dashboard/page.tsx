'use client';

import { useState, useEffect, useCallback, FormEvent } from 'react';
import Navbar from '@/components/Navbar';
import api, { QueueItem, QueueStats } from '@/lib/api';

interface AutomationStatus {
    playwright_available: boolean;
    logged_in: boolean;
    browser_running: boolean;
}

interface QueuedContact {
    id: string;
    name: string;
    title: string;
    company: string;
    priority: number;
    status: 'sent' | 'pending' | 'queued' | 'scheduled' | 'failed' | 'accepted' | 'processing' | 'declined' | 'cancelled';
    scheduledFor?: string;
    sentAt?: string;
}

export default function DashboardPage() {
    const [contacts, setContacts] = useState<QueuedContact[]>([]);
    const [stats, setStats] = useState<QueueStats | null>(null);
    const [recentActivity, setRecentActivity] = useState<QueueItem[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [isPaused, setIsPaused] = useState(false);
    const [filter, setFilter] = useState<'all' | 'sent' | 'pending' | 'queued'>('all');
    const [automationStatus, setAutomationStatus] = useState<AutomationStatus | null>(null);
    const [showLoginModal, setShowLoginModal] = useState(false);
    const [isEnriching, setIsEnriching] = useState(false);

    const fetchData = useCallback(async () => {
        try {
            const [statusData, recentData, automationData] = await Promise.all([
                api.getQueueStatus(),
                api.getRecentActivity(10),
                api.getAutomationStatus()
            ]);

            // Convert API data to our format
            const allContacts: QueuedContact[] = [
                ...statusData.today_scheduled.map(item => ({
                    id: item.id,
                    name: item.contact_name,
                    title: item.contact_title || 'Unknown',
                    company: item.contact_company || 'Unknown',
                    priority: item.priority_score,
                    status: item.status as QueuedContact['status'],
                    scheduledFor: item.scheduled_for ? formatDate(item.scheduled_for) : undefined,
                    sentAt: item.sent_at ? formatDate(item.sent_at) : undefined,
                })),
                ...statusData.recent_activity.map(item => ({
                    id: item.id,
                    name: item.contact_name,
                    title: item.contact_title || 'Unknown',
                    company: item.contact_company || 'Unknown',
                    priority: item.priority_score,
                    status: item.status as QueuedContact['status'],
                    scheduledFor: item.scheduled_for ? formatDate(item.scheduled_for) : undefined,
                    sentAt: item.sent_at ? formatDate(item.sent_at) : undefined,
                }))
            ];

            // Remove duplicates
            const uniqueContacts = allContacts.filter((contact, index, self) =>
                index === self.findIndex(c => c.id === contact.id)
            );

            setContacts(uniqueContacts);
            setStats(statusData.stats);
            setRecentActivity(recentData);
            setIsPaused(statusData.is_paused);
            setAutomationStatus(automationData);
            setError(null);
        } catch (err) {
            console.error('Failed to fetch queue data:', err);
            setError(err instanceof Error ? err.message : 'Failed to load data');
        } finally {
            setIsLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchData();

        // Refresh every 30 seconds
        const interval = setInterval(fetchData, 30000);
        return () => clearInterval(interval);
    }, [fetchData]);

    const formatDate = (dateStr: string) => {
        const date = new Date(dateStr);
        const now = new Date();
        const isToday = date.toDateString() === now.toDateString();

        if (isToday) {
            return `Today, ${date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}`;
        }

        const tomorrow = new Date(now);
        tomorrow.setDate(tomorrow.getDate() + 1);
        if (date.toDateString() === tomorrow.toDateString()) {
            return `Tomorrow, ${date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}`;
        }

        return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    };

    const handlePauseResume = async () => {
        try {
            if (isPaused) {
                await api.resumeQueue();
                setIsPaused(false);
            } else {
                await api.pauseQueue();
                setIsPaused(true);
            }
        } catch (err) {
            console.error('Failed to pause/resume:', err);
        }
    };

    const handleLoginSuccess = () => {
        fetchData();
    };

    const handleEnrich = async () => {
        try {
            setIsEnriching(true);
            await api.enrichQueueWithLinkedInUrls();
        } catch (err) {
            console.error('Failed to start enrichment:', err);
        } finally {
            setIsEnriching(false);
        }
    };

    const handlePopulateDemo = async () => {
        try {
            setIsLoading(true);
            await api.populateDemoData(25);
            await fetchData();
        } catch (err) {
            console.error('Failed to populate demo:', err);
            setError(err instanceof Error ? err.message : 'Failed to add demo data');
        } finally {
            setIsLoading(false);
        }
    };

    const getStatusBadge = (status: string) => {
        switch (status) {
            case 'accepted':
                return <span className="badge badge-success">Accepted</span>;
            case 'sent':
                return <span className="badge badge-pending">Sent</span>;
            case 'pending':
            case 'scheduled':
                return <span className="badge badge-warning">Scheduled</span>;
            case 'processing':
                return <span className="badge badge-warning">Processing</span>;
            case 'queued':
                return <span className="badge" style={{ background: 'var(--bg-accent)', color: 'var(--text-secondary)' }}>Queued</span>;
            case 'failed':
                return <span className="badge" style={{ background: 'rgba(239, 68, 68, 0.1)', color: 'var(--error)' }}>Failed</span>;
            case 'declined':
                return <span className="badge" style={{ background: 'rgba(239, 68, 68, 0.1)', color: 'var(--error)' }}>Declined</span>;
            case 'cancelled':
                return <span className="badge" style={{ background: 'var(--bg-accent)', color: 'var(--text-muted)' }}>Cancelled</span>;
            default:
                return null;
        }
    };

    const filteredContacts = contacts.filter(contact => {
        if (filter === 'all') return true;
        if (filter === 'sent') return contact.status === 'sent' || contact.status === 'accepted';
        if (filter === 'pending') return contact.status === 'scheduled' || contact.status === 'processing';
        if (filter === 'queued') return contact.status === 'queued';
        return true;
    });

    // Calculate stats from actual data or API stats
    const sent = stats?.sent_total || contacts.filter(c => c.status === 'sent' || c.status === 'accepted').length;
    const accepted = stats?.accepted || contacts.filter(c => c.status === 'accepted').length;
    const pending = contacts.filter(c => c.status === 'scheduled' || c.status === 'processing').length;
    const queued = stats?.queued || contacts.filter(c => c.status === 'queued').length;
    const total = stats?.total || contacts.length;
    const acceptanceRate = stats?.acceptance_rate || (sent > 0 ? Math.round((accepted / sent) * 100) : 0);

    if (isLoading && contacts.length === 0) {
        return (
            <main>
                <Navbar />
                <div className="container" style={{ paddingTop: '100px', textAlign: 'center' }}>
                    <div className="spinner" style={{ margin: '0 auto 24px' }}></div>
                    <p style={{ color: 'var(--text-secondary)' }}>Loading dashboard...</p>
                </div>
                <style jsx>{`
                    .spinner {
                        width: 40px;
                        height: 40px;
                        border: 3px solid var(--border-color);
                        border-top-color: var(--accent-primary);
                        border-radius: 50%;
                        animation: spin 1s linear infinite;
                    }
                    @keyframes spin {
                        to { transform: rotate(360deg); }
                    }
                `}</style>
            </main>
        );
    }

    return (
        <main>
            <Navbar />

            <div className="container" style={{ paddingTop: '32px', paddingBottom: '60px' }}>
                {/* Header */}
                <div className="flex-between flex-col-mobile" style={{ marginBottom: '24px', gap: '16px' }}>
                    <div>
                        <h1 style={{ fontSize: 'clamp(1.5rem, 4vw, 1.75rem)', marginBottom: '8px' }}>Dashboard</h1>
                        <p style={{ color: 'var(--text-secondary)', fontSize: 'clamp(0.875rem, 2vw, 1rem)' }}>
                            {isPaused ? (
                                <span style={{ color: 'var(--warning)' }}>⏸️ Queue paused</span>
                            ) : (
                                <>Remaining today: <span style={{ fontWeight: 500 }}>{stats?.remaining_today || 20}/{stats?.daily_limit || 20}</span></>
                            )}
                        </p>
                    </div>
                    <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
                        {automationStatus && !automationStatus.logged_in && (
                            <button
                                className="btn"
                                style={{ background: '#0a66c2', color: 'white', border: 'none' }}
                                onClick={() => setShowLoginModal(true)}
                            >
                                Connect LinkedIn
                            </button>
                        )}
                        {automationStatus && automationStatus.logged_in && (
                            <button
                                className="btn"
                                style={{ background: '#e8f4f9', color: '#0a66c2', border: '1px solid #0a66c2' }}
                                onClick={() => { }}
                                title="Connected to LinkedIn"
                            >
                                <span style={{ marginRight: '6px' }}>●</span> Connected
                            </button>
                        )}
                        <button
                            className="btn btn-secondary"
                            onClick={handleEnrich}
                            disabled={isEnriching}
                        >
                            {isEnriching ? 'Searching...' : 'Find Profiles'}
                        </button>
                        {total === 0 && (
                            <button
                                className="btn btn-secondary"
                                onClick={handlePopulateDemo}
                                disabled={isLoading}
                            >
                                + Add Demo Data
                            </button>
                        )}
                        <button
                            className="btn btn-secondary"
                            onClick={handlePauseResume}
                            style={{ minWidth: '100px' }}
                        >
                            {isPaused ? '▶️ Resume' : '⏸️ Pause'}
                        </button>
                        <a href="/upload" className="btn btn-primary" style={{ padding: '10px 20px', fontSize: '0.875rem' }}>
                            + New Upload
                        </a>
                    </div>
                </div>

                {/* Error Message */}
                {error && (
                    <div style={{
                        padding: '12px 16px',
                        background: 'rgba(220, 38, 38, 0.1)',
                        border: '1px solid rgba(220, 38, 38, 0.3)',
                        borderRadius: 'var(--radius-md)',
                        color: '#dc2626',
                        fontSize: '0.875rem',
                        marginBottom: '24px'
                    }}>
                        {error}
                    </div>
                )}

                {/* Stats Grid */}
                <div className="grid-4" style={{ marginBottom: '24px' }}>
                    <StatCard value={total.toString()} label="Total Contacts" color="var(--text-primary)" />
                    <StatCard value={sent.toString()} label="Sent" color="var(--accent-primary)" />
                    <StatCard value={accepted.toString()} label="Accepted" color="var(--success)" />
                    <StatCard value={`${acceptanceRate}%`} label="Acceptance Rate" color="var(--success)" />
                </div>

                {/* Progress Section */}
                <div className="card" style={{ marginBottom: '24px' }}>
                    <div className="flex-between flex-col-mobile" style={{ marginBottom: '16px', gap: '12px' }}>
                        <h3 style={{ margin: 0 }}>Queue Progress</h3>
                        <span style={{ color: 'var(--text-secondary)', fontSize: '0.875rem' }}>
                            {sent} of {total} sent
                        </span>
                    </div>

                    <div className="progress-bar" style={{ marginBottom: '12px' }}>
                        <div className="progress-fill" style={{ width: total > 0 ? `${(sent / total) * 100}%` : '0%' }} />
                    </div>

                    <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap' }}>
                        <ProgressLegend color="var(--accent-primary)" label={`${sent} Sent`} />
                        <ProgressLegend color="var(--warning)" label={`${pending} Scheduled`} />
                        <ProgressLegend color="var(--bg-accent)" label={`${queued} Queued`} />
                    </div>
                </div>

                {/* Queue Table */}
                <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
                    <div className="flex-between flex-col-mobile" style={{ padding: '16px', borderBottom: '1px solid var(--border-color)', gap: '12px' }}>
                        <h3 style={{ margin: 0 }}>Connection Queue</h3>
                        <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                            <FilterButton label="All" active={filter === 'all'} onClick={() => setFilter('all')} />
                            <FilterButton label="Sent" active={filter === 'sent'} onClick={() => setFilter('sent')} />
                            <FilterButton label="Scheduled" active={filter === 'pending'} onClick={() => setFilter('pending')} />
                            <FilterButton label="Queued" active={filter === 'queued'} onClick={() => setFilter('queued')} />
                        </div>
                    </div>

                    {filteredContacts.length === 0 ? (
                        <div style={{ padding: '48px 24px', textAlign: 'center', color: 'var(--text-muted)' }}>
                            <p>No contacts in queue</p>
                            <p style={{ fontSize: '0.875rem', marginTop: '8px' }}>
                                <a href="/upload" style={{ color: 'var(--accent-primary)' }}>Upload a file</a> to get started
                            </p>
                        </div>
                    ) : (
                        <div style={{ overflowX: 'auto' }}>
                            <table className="table">
                                <thead>
                                    <tr>
                                        <th>Contact</th>
                                        <th className="hide-mobile">Company</th>
                                        <th className="hide-mobile">Priority</th>
                                        <th>Status</th>
                                        <th className="hide-mobile" style={{ textAlign: 'right' }}>Time</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {filteredContacts.map((contact) => (
                                        <tr key={contact.id}>
                                            <td>
                                                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                                                    <div style={{
                                                        width: '36px',
                                                        height: '36px',
                                                        borderRadius: '50%',
                                                        background: 'var(--bg-accent)',
                                                        display: 'flex',
                                                        alignItems: 'center',
                                                        justifyContent: 'center',
                                                        fontWeight: 600,
                                                        fontSize: '0.75rem',
                                                        color: 'var(--text-secondary)',
                                                        flexShrink: 0
                                                    }}>
                                                        {contact.name.split(' ').map(n => n[0]).join('')}
                                                    </div>
                                                    <div>
                                                        <div style={{ fontWeight: 500 }}>{contact.name}</div>
                                                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{contact.title}</div>
                                                    </div>
                                                </div>
                                            </td>
                                            <td className="hide-mobile" style={{ color: 'var(--text-secondary)' }}>{contact.company}</td>
                                            <td className="hide-mobile">
                                                <PriorityIndicator value={contact.priority} />
                                            </td>
                                            <td>{getStatusBadge(contact.status)}</td>
                                            <td className="hide-mobile" style={{ textAlign: 'right', color: 'var(--text-muted)', fontSize: '0.875rem' }}>
                                                {contact.sentAt || contact.scheduledFor || '-'}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    )}
                </div>

                {/* Activity Timeline */}
                {recentActivity.length > 0 && (
                    <div style={{ marginTop: '24px' }}>
                        <h3 style={{ marginBottom: '16px' }}>Recent Activity</h3>
                        <div className="card">
                            {recentActivity.slice(0, 5).map((item, index) => (
                                <ActivityItem
                                    key={item.id}
                                    text={getActivityText(item)}
                                    time={item.sent_at ? formatTimeAgo(item.sent_at) : ''}
                                    type={item.status === 'accepted' ? 'success' : 'sent'}
                                    isLast={index === Math.min(recentActivity.length - 1, 4)}
                                />
                            ))}
                        </div>
                    </div>
                )}
            </div>



            {showLoginModal && (
                <LoginModal onClose={() => setShowLoginModal(false)} onSuccess={handleLoginSuccess} />
            )}
        </main>
    );
}

function LoginModal({ onClose, onSuccess }: { onClose: () => void; onSuccess: () => void }) {
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const handleSubmit = async (e: FormEvent) => {
        e.preventDefault();
        setIsLoading(true);
        setError(null);
        try {
            await api.loginToLinkedIn(email, password);
            onSuccess();
            onClose();
        } catch (err: any) {
            setError(err.message || 'Login failed');
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div style={{
            position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
            background: 'rgba(0,0,0,0.5)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000
        }}>
            <div className="card" style={{ width: '100%', maxWidth: '400px', padding: '24px' }}>
                <h2 style={{ marginTop: 0 }}>Connect LinkedIn</h2>
                <p style={{ color: 'var(--text-secondary)', marginBottom: '20px' }}>
                    Log in to allow the automation bot to send connection requests on your behalf.
                </p>
                {error && <div style={{ color: 'var(--error)', marginBottom: '16px', fontSize: '0.875rem' }}>{error}</div>}
                <form onSubmit={handleSubmit}>
                    <div style={{ marginBottom: '16px' }}>
                        <label style={{ display: 'block', marginBottom: '8px', fontSize: '0.875rem' }}>Email</label>
                        <input
                            type="text"
                            className="input"
                            value={email}
                            onChange={e => setEmail(e.target.value)}
                            required
                            style={{ width: '100%' }}
                        />
                    </div>
                    <div style={{ marginBottom: '24px' }}>
                        <label style={{ display: 'block', marginBottom: '8px', fontSize: '0.875rem' }}>Password</label>
                        <input
                            type="password"
                            className="input"
                            value={password}
                            onChange={e => setPassword(e.target.value)}
                            required
                            style={{ width: '100%' }}
                        />
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px' }}>
                        <button type="button" className="btn btn-secondary" onClick={onClose} disabled={isLoading}>Cancel</button>
                        <button type="submit" className="btn btn-primary" disabled={isLoading}>
                            {isLoading ? 'Connecting...' : 'Connect'}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
}

function getActivityText(item: QueueItem): string {
    switch (item.status) {
        case 'accepted':
            return `${item.contact_name} accepted your connection request`;
        case 'sent':
            return `Connection request sent to ${item.contact_name}`;
        case 'failed':
            return `Failed to send connection to ${item.contact_name}`;
        case 'declined':
            return `${item.contact_name} declined your connection request`;
        default:
            return `${item.contact_name} - ${item.status}`;
    }
}

function formatTimeAgo(dateStr: string): string {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins} minute${diffMins > 1 ? 's' : ''} ago`;
    if (diffHours < 24) return `${diffHours} hour${diffHours > 1 ? 's' : ''} ago`;
    return `${diffDays} day${diffDays > 1 ? 's' : ''} ago`;
}

function StatCard({ value, label, color }: { value: string; label: string; color: string }) {
    return (
        <div className="card stat-card">
            <div className="stat-value" style={{ color }}>{value}</div>
            <div className="stat-label">{label}</div>
        </div>
    );
}

function ProgressLegend({ color, label }: { color: string; label: string }) {
    return (
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <div style={{ width: '10px', height: '10px', borderRadius: '2px', background: color, flexShrink: 0 }} />
            <span style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>{label}</span>
        </div>
    );
}

function FilterButton({ label, active = false, onClick }: { label: string; active?: boolean; onClick: () => void }) {
    return (
        <button
            onClick={onClick}
            style={{
                padding: '6px 12px',
                fontSize: '0.8125rem',
                fontWeight: 500,
                border: 'none',
                borderRadius: '6px',
                background: active ? 'var(--bg-accent)' : 'transparent',
                color: active ? 'var(--text-primary)' : 'var(--text-muted)',
                cursor: 'pointer'
            }}
        >
            {label}
        </button>
    );
}

function PriorityIndicator({ value }: { value: number }) {
    const color = value >= 70 ? 'var(--success)' : value >= 40 ? 'var(--warning)' : 'var(--text-muted)';
    return (
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <div style={{
                width: '40px',
                height: '4px',
                background: 'var(--bg-accent)',
                borderRadius: '2px',
                overflow: 'hidden'
            }}>
                <div style={{
                    width: `${value}%`,
                    height: '100%',
                    background: color,
                    borderRadius: '2px'
                }} />
            </div>
            <span style={{ fontSize: '0.8125rem', color, fontWeight: 500 }}>{value}</span>
        </div>
    );
}

function ActivityItem({ text, time, type, isLast = false }: { text: string; time: string; type: 'success' | 'sent'; isLast?: boolean }) {
    return (
        <div style={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: '12px',
            paddingBottom: isLast ? 0 : '16px',
            marginBottom: isLast ? 0 : '16px',
            borderBottom: isLast ? 'none' : '1px solid var(--border-color)'
        }}>
            <div style={{
                width: '24px',
                height: '24px',
                borderRadius: '50%',
                background: type === 'success' ? 'rgba(34, 197, 94, 0.1)' : 'var(--accent-light)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0
            }}>
                {type === 'success' ? (
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="var(--success)" strokeWidth="3">
                        <polyline points="20 6 9 17 4 12" />
                    </svg>
                ) : (
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="var(--accent-primary)" strokeWidth="2">
                        <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
                    </svg>
                )}
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
                <p style={{ margin: 0, fontSize: '0.9375rem' }}>{text}</p>
                {time && <p style={{ margin: '4px 0 0', color: 'var(--text-muted)', fontSize: '0.8125rem' }}>{time}</p>}
            </div>
        </div>
    );
}
