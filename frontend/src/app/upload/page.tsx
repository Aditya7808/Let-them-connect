'use client';

import { useState, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import Navbar from '@/components/Navbar';
import api, { ScoredContact } from '@/lib/api';

interface Contact {
    id: string;
    name: string;
    title: string;
    company: string;
    priority: number;
    status: 'pending' | 'queued';
    email?: string;
    linkedin_url?: string;
    priority_reasons: string[];
}

export default function UploadPage() {
    const router = useRouter();
    const [file, setFile] = useState<File | null>(null);
    const [isDragging, setIsDragging] = useState(false);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [contacts, setContacts] = useState<Contact[]>([]);
    const [eventName, setEventName] = useState('');
    const [priorityKeywords, setPriorityKeywords] = useState('CEO, CTO, VP, Director, Founder');
    const [targetCompanies, setTargetCompanies] = useState('');
    const [messageTemplate, setMessageTemplate] = useState(
        "Hi {firstName}, great connecting with you at {eventName}! Would love to stay in touch."
    );
    const [step, setStep] = useState<'upload' | 'preview' | 'settings'>('upload');
    const [scoreDistribution, setScoreDistribution] = useState<{
        high: number;
        medium: number;
        low: number;
        average: number;
    } | null>(null);

    const handleDragOver = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(true);
    }, []);

    const handleDragLeave = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
    }, []);

    const handleDrop = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
        const droppedFile = e.dataTransfer.files[0];
        if (droppedFile) {
            processFile(droppedFile);
        }
    }, []);

    const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
        const selectedFile = e.target.files?.[0];
        if (selectedFile) {
            processFile(selectedFile);
        }
    };

    const processFile = async (selectedFile: File) => {
        // Validate file type
        const validTypes = ['application/pdf', 'text/csv', 'application/vnd.ms-excel',
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'];
        const validExtensions = ['.pdf', '.csv', '.xlsx', '.xls'];

        const hasValidType = validTypes.includes(selectedFile.type);
        const hasValidExtension = validExtensions.some(ext =>
            selectedFile.name.toLowerCase().endsWith(ext)
        );

        if (!hasValidType && !hasValidExtension) {
            setError('Please upload a PDF, CSV, or Excel file');
            return;
        }

        setFile(selectedFile);
        setIsLoading(true);
        setError(null);

        try {
            // Call the real API
            const result = await api.uploadAndExtract(selectedFile, {
                priorityKeywords: priorityKeywords,
                targetCompanies: targetCompanies,
            });

            if (!result.success) {
                setError('Failed to parse file. Please try again.');
                setIsLoading(false);
                return;
            }

            // Convert API response to our Contact format
            const parsedContacts: Contact[] = result.contacts.map((c: ScoredContact, index: number) => ({
                id: `contact-${index}`,
                name: c.name,
                title: c.title || 'Unknown',
                company: c.company || 'Unknown',
                priority: c.priority_score,
                status: 'pending' as const,
                email: c.email,
                linkedin_url: c.linkedin_url,
                priority_reasons: c.priority_reasons || [],
            }));

            setContacts(parsedContacts);
            setScoreDistribution(result.score_distribution);
            setStep('preview');
        } catch (err) {
            console.error('Upload error:', err);
            setError(err instanceof Error ? err.message : 'Failed to upload file');
        } finally {
            setIsLoading(false);
        }
    };

    const getPriorityColor = (priority: number) => {
        if (priority >= 70) return 'var(--success)';
        if (priority >= 40) return 'var(--warning)';
        return 'var(--text-muted)';
    };

    const handleStartQueue = async () => {
        setIsLoading(true);
        setError(null);

        try {
            // Generate connection notes using template
            const firstName = (name: string) => name.split(' ')[0];

            // Prepare contacts for queue
            const queueContacts = contacts.map(contact => ({
                contact_name: contact.name,
                contact_title: contact.title !== 'Unknown' ? contact.title : undefined,
                contact_company: contact.company !== 'Unknown' ? contact.company : undefined,
                contact_email: contact.email,
                linkedin_url: contact.linkedin_url,
                priority_score: contact.priority,
                connection_note: messageTemplate
                    .replace('{firstName}', firstName(contact.name))
                    .replace('{lastName}', contact.name.split(' ').slice(1).join(' '))
                    .replace('{company}', contact.company)
                    .replace('{eventName}', eventName || 'the event'),
                event_name: eventName || undefined,
            }));

            // Add to queue via API
            const result = await api.addToQueue({
                contacts: queueContacts,
                event_name: eventName || undefined,
            });

            console.log('Queue result:', result);

            // Navigate to dashboard
            router.push('/dashboard');
        } catch (err) {
            console.error('Queue error:', err);
            setError(err instanceof Error ? err.message : 'Failed to add to queue');
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <main>
            <Navbar />

            <div className="container" style={{ paddingTop: '32px', paddingBottom: '60px' }}>
                {/* Header */}
                <div style={{ maxWidth: '640px', margin: '0 auto 32px', textAlign: 'center' }}>
                    <h1 style={{ fontSize: 'clamp(1.5rem, 4vw, 2rem)', marginBottom: '12px' }}>Upload Attendee List</h1>
                    <p style={{ color: 'var(--text-secondary)', fontSize: 'clamp(0.875rem, 2vw, 1rem)' }}>
                        Upload your PDF or CSV file and we will extract the contacts for you
                    </p>
                </div>

                {/* Error Message */}
                {error && (
                    <div style={{
                        maxWidth: '640px',
                        margin: '0 auto 24px',
                        padding: '12px 16px',
                        background: 'rgba(220, 38, 38, 0.1)',
                        border: '1px solid rgba(220, 38, 38, 0.3)',
                        borderRadius: 'var(--radius-md)',
                        color: '#dc2626',
                        fontSize: '0.875rem'
                    }}>
                        {error}
                    </div>
                )}

                {/* Steps Indicator */}
                <div style={{ display: 'flex', justifyContent: 'center', gap: '24px', marginBottom: '32px', flexWrap: 'wrap' }}>
                    <StepIndicator number={1} label="Upload" active={step === 'upload'} completed={step !== 'upload'} />
                    <StepIndicator number={2} label="Preview" active={step === 'preview'} completed={step === 'settings'} />
                    <StepIndicator number={3} label="Settings" active={step === 'settings'} completed={false} />
                </div>

                {/* Step 1: Upload */}
                {step === 'upload' && (
                    <div style={{ maxWidth: '640px', margin: '0 auto' }}>
                        <div
                            className={`upload-zone ${isDragging ? 'drag-over' : ''}`}
                            onDragOver={handleDragOver}
                            onDragLeave={handleDragLeave}
                            onDrop={handleDrop}
                            onClick={() => document.getElementById('file-input')?.click()}
                            style={{ opacity: isLoading ? 0.6 : 1, pointerEvents: isLoading ? 'none' : 'auto' }}
                        >
                            <input
                                id="file-input"
                                type="file"
                                accept=".pdf,.csv,.xlsx,.xls"
                                onChange={handleFileSelect}
                                style={{ display: 'none' }}
                            />

                            {isLoading ? (
                                <div style={{ textAlign: 'center' }}>
                                    <div className="spinner" style={{ margin: '0 auto 16px' }}></div>
                                    <p style={{ fontWeight: 500 }}>Processing file...</p>
                                    <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>
                                        Extracting and scoring contacts
                                    </p>
                                </div>
                            ) : (
                                <>
                                    <div style={{ marginBottom: '16px' }}>
                                        <svg width="48" height="48" viewBox="0 0 48 48" fill="none" style={{ margin: '0 auto', display: 'block', opacity: 0.4 }}>
                                            <path d="M24 32V16M24 16L18 22M24 16L30 22" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                                            <path d="M8 32V36C8 38.2091 9.79086 40 12 40H36C38.2091 40 40 38.2091 40 36V32" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                                        </svg>
                                    </div>

                                    <p style={{ fontWeight: 500, marginBottom: '8px' }}>
                                        Drag and drop your file here
                                    </p>
                                    <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>
                                        or click to browse - PDF, CSV, or Excel supported
                                    </p>
                                </>
                            )}
                        </div>
                    </div>
                )}

                {/* Step 2: Preview */}
                {step === 'preview' && (
                    <div className="animate-fade-in">
                        {/* File Info */}
                        <div className="card flex-between flex-col-mobile" style={{ marginBottom: '24px', gap: '16px' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                                <div style={{
                                    width: '48px',
                                    height: '48px',
                                    background: 'var(--accent-light)',
                                    borderRadius: 'var(--radius-md)',
                                    display: 'flex',
                                    alignItems: 'center',
                                    justifyContent: 'center',
                                    color: 'var(--accent-primary)',
                                    fontWeight: 600,
                                    flexShrink: 0
                                }}>
                                    {file?.name.split('.').pop()?.toUpperCase() || 'FILE'}
                                </div>
                                <div>
                                    <p style={{ fontWeight: 500 }}>{file?.name || 'attendees.pdf'}</p>
                                    <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>
                                        {contacts.length} contacts extracted
                                    </p>
                                </div>
                            </div>
                            <button
                                className="btn btn-secondary"
                                onClick={() => { setFile(null); setContacts([]); setStep('upload'); setError(null); }}
                                style={{ padding: '8px 16px', fontSize: '0.875rem' }}
                            >
                                Change File
                            </button>
                        </div>

                        {/* Score Distribution */}
                        {scoreDistribution && (
                            <div className="card" style={{ marginBottom: '24px' }}>
                                <h3 style={{ marginBottom: '16px' }}>Score Distribution</h3>
                                <div className="grid-3">
                                    <div style={{ textAlign: 'center' }}>
                                        <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--success)' }}>
                                            {scoreDistribution.high}
                                        </div>
                                        <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>High Priority (70+)</div>
                                    </div>
                                    <div style={{ textAlign: 'center' }}>
                                        <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--warning)' }}>
                                            {scoreDistribution.medium}
                                        </div>
                                        <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>Medium (40-69)</div>
                                    </div>
                                    <div style={{ textAlign: 'center' }}>
                                        <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-muted)' }}>
                                            {scoreDistribution.low}
                                        </div>
                                        <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>Low Priority</div>
                                    </div>
                                </div>
                            </div>
                        )}

                        {/* Contacts Table */}
                        <div className="card" style={{ padding: 0, overflow: 'hidden', marginBottom: '24px' }}>
                            <div className="flex-between flex-col-mobile" style={{ padding: '16px', borderBottom: '1px solid var(--border-color)', gap: '12px' }}>
                                <h3 style={{ margin: 0 }}>Extracted Contacts</h3>
                                <span className="badge badge-pending">{contacts.length} contacts</span>
                            </div>
                            <div style={{ overflowX: 'auto' }}>
                                <table className="table">
                                    <thead>
                                        <tr>
                                            <th>Name</th>
                                            <th className="hide-mobile">Title</th>
                                            <th className="hide-mobile">Company</th>
                                            <th style={{ textAlign: 'right' }}>Priority</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {contacts.sort((a, b) => b.priority - a.priority).map((contact) => (
                                            <tr key={contact.id}>
                                                <td>
                                                    <div>
                                                        <div style={{ fontWeight: 500 }}>{contact.name}</div>
                                                        <div className="show-mobile" style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                                                            {contact.title} at {contact.company}
                                                        </div>
                                                        {contact.priority_reasons.length > 0 && (
                                                            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                                                                {contact.priority_reasons[0]}
                                                            </div>
                                                        )}
                                                    </div>
                                                </td>
                                                <td className="hide-mobile" style={{ color: 'var(--text-secondary)' }}>{contact.title}</td>
                                                <td className="hide-mobile" style={{ color: 'var(--text-secondary)' }}>{contact.company}</td>
                                                <td style={{ textAlign: 'right' }}>
                                                    <span style={{
                                                        color: getPriorityColor(contact.priority),
                                                        fontWeight: 600
                                                    }}>
                                                        {contact.priority}
                                                    </span>
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </div>

                        {/* Actions */}
                        <div className="flex-between flex-col-mobile" style={{ gap: '12px' }}>
                            <button className="btn btn-secondary" onClick={() => setStep('upload')} style={{ width: '100%', maxWidth: '200px' }}>
                                Back
                            </button>
                            <button className="btn btn-primary" onClick={() => setStep('settings')} style={{ width: '100%', maxWidth: '200px' }}>
                                Continue to Settings
                            </button>
                        </div>
                    </div>
                )}

                {/* Step 3: Settings */}
                {step === 'settings' && (
                    <div className="animate-fade-in" style={{ maxWidth: '640px', margin: '0 auto' }}>
                        {/* Event Name */}
                        <div className="card" style={{ marginBottom: '16px' }}>
                            <label style={{ display: 'block', marginBottom: '8px', fontWeight: 500 }}>
                                Event Name
                            </label>
                            <input
                                type="text"
                                className="input"
                                placeholder="e.g., TechCrunch Disrupt 2026"
                                value={eventName}
                                onChange={(e) => setEventName(e.target.value)}
                            />
                            <p style={{ color: 'var(--text-muted)', fontSize: '0.8125rem', marginTop: '8px' }}>
                                Used for personalized connection notes
                            </p>
                        </div>

                        {/* Message Template */}
                        <div className="card" style={{ marginBottom: '16px' }}>
                            <label style={{ display: 'block', marginBottom: '8px', fontWeight: 500 }}>
                                Connection Note Template
                            </label>
                            <textarea
                                className="input"
                                rows={3}
                                placeholder="Hi {firstName}, great meeting you at..."
                                value={messageTemplate}
                                onChange={(e) => setMessageTemplate(e.target.value)}
                                style={{ resize: 'vertical', minHeight: '100px' }}
                            />
                            <p style={{ color: 'var(--text-muted)', fontSize: '0.8125rem', marginTop: '8px' }}>
                                Variables: {'{firstName}'}, {'{lastName}'}, {'{company}'}, {'{eventName}'}
                            </p>
                        </div>

                        {/* Queue Summary */}
                        <div className="card" style={{ background: 'var(--accent-light)', border: 'none', marginBottom: '24px' }}>
                            <h3 style={{ marginBottom: '16px' }}>Queue Summary</h3>
                            <div className="grid-3">
                                <div style={{ textAlign: 'center' }}>
                                    <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--accent-primary)' }}>
                                        {contacts.length}
                                    </div>
                                    <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>Total Contacts</div>
                                </div>
                                <div style={{ textAlign: 'center' }}>
                                    <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--accent-primary)' }}>
                                        20/day
                                    </div>
                                    <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>Send Rate</div>
                                </div>
                                <div style={{ textAlign: 'center' }}>
                                    <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--accent-primary)' }}>
                                        ~{Math.ceil(contacts.length / 20)} days
                                    </div>
                                    <div style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)' }}>Est. Duration</div>
                                </div>
                            </div>
                        </div>

                        {/* Actions */}
                        <div className="flex-between flex-col-mobile" style={{ gap: '12px' }}>
                            <button className="btn btn-secondary" onClick={() => setStep('preview')} style={{ width: '100%', maxWidth: '200px' }}>
                                Back
                            </button>
                            <button
                                className="btn btn-primary"
                                onClick={handleStartQueue}
                                disabled={isLoading}
                                style={{ width: '100%', maxWidth: '200px', opacity: isLoading ? 0.7 : 1 }}
                            >
                                {isLoading ? 'Adding to Queue...' : 'Start Queue'}
                                {!isLoading && (
                                    <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                                        <path d="M3 8H13M13 8L9 4M13 8L9 12" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                                    </svg>
                                )}
                            </button>
                        </div>
                    </div>
                )}
            </div>


        </main>
    );
}

function StepIndicator({ number, label, active, completed }: { number: number; label: string; active: boolean; completed: boolean }) {
    return (
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div style={{
                width: '28px',
                height: '28px',
                borderRadius: '50%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: '0.8125rem',
                fontWeight: 600,
                background: active ? 'var(--accent-primary)' : completed ? 'var(--success)' : 'var(--bg-accent)',
                color: active || completed ? 'white' : 'var(--text-muted)',
                transition: 'all 0.2s ease'
            }}>
                {completed ? (
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                        <polyline points="20 6 9 17 4 12" />
                    </svg>
                ) : number}
            </div>
            <span style={{
                fontWeight: active ? 500 : 400,
                color: active ? 'var(--text-primary)' : 'var(--text-muted)',
                fontSize: '0.9375rem'
            }}>
                {label}
            </span>
        </div>
    );
}
