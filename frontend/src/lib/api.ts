/**
 * Invite Automator - API Client
 * Handles all communication with the backend API
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// ============================================================
// Types
// ============================================================

export interface ExtractedContact {
    name: string;
    title?: string;
    company?: string;
    email?: string;
    linkedin_url?: string;
    confidence: 'high' | 'medium' | 'low';
    row_number?: number;
}

export interface ScoredContact extends ExtractedContact {
    priority_score: number;
    priority_reasons: string[];
}

export interface ParseResult {
    success: boolean;
    contacts: ExtractedContact[];
    total_extracted: number;
    warnings: string[];
    detected_columns?: string[];
    processing_time_ms: number;
}

export interface ParseAndScoreResult {
    success: boolean;
    contacts: ScoredContact[];
    total_extracted: number;
    score_distribution: {
        high: number;
        medium: number;
        low: number;
        average: number;
        highest: number;
        lowest: number;
    };
    warnings: string[];
    processing_time_ms: number;
}

export interface QueueStats {
    total: number;
    queued: number;
    scheduled: number;
    sent_today: number;
    sent_total: number;
    accepted: number;
    failed: number;
    acceptance_rate: number;
    daily_limit: number;
    remaining_today: number;
}

export interface QueueItem {
    id: string;
    contact_name: string;
    contact_title?: string;
    contact_company?: string;
    priority_score: number;
    status: 'queued' | 'scheduled' | 'processing' | 'sent' | 'accepted' | 'declined' | 'failed' | 'cancelled';
    scheduled_for?: string;
    sent_at?: string;
    connection_note: string;
    event_name?: string;
}

export interface QueueStatus {
    stats: QueueStats;
    today_scheduled: QueueItem[];
    recent_activity: QueueItem[];
    is_paused: boolean;
}

export interface AddToQueueRequest {
    contacts: {
        contact_name: string;
        contact_title?: string;
        contact_company?: string;
        contact_email?: string;
        linkedin_url?: string;
        priority_score: number;
        connection_note: string;
        event_name?: string;
    }[];
    event_name?: string;
}

export interface AddToQueueResponse {
    added: number;
    scheduled: number;
    estimated_completion_days: number;
    first_scheduled?: string;
    queue_stats: QueueStats;
}

// ============================================================
// API Client Class
// ============================================================

class ApiClient {
    private baseUrl: string;

    constructor(baseUrl: string = API_BASE_URL) {
        this.baseUrl = baseUrl;
    }

    private async request<T>(
        endpoint: string,
        options: RequestInit = {}
    ): Promise<T> {
        const url = `${this.baseUrl}${endpoint}`;

        try {
            const response = await fetch(url, {
                ...options,
                headers: {
                    ...options.headers,
                },
            });

            if (!response.ok) {
                const error = await response.json().catch(() => ({}));
                throw new Error(error.detail || `API Error: ${response.status}`);
            }

            return response.json();
        } catch (error) {
            if (error instanceof Error) {
                throw error;
            }
            throw new Error('Network error');
        }
    }

    // ============================================================
    // Health Check
    // ============================================================

    async healthCheck(): Promise<{ status: string; version: string }> {
        return this.request('/health');
    }

    // ============================================================
    // Parsing Endpoints
    // ============================================================

    async uploadAndExtract(
        file: File,
        options?: {
            priorityKeywords?: string;
            targetCompanies?: string;
            negativeKeywords?: string;
        }
    ): Promise<ParseAndScoreResult> {
        const formData = new FormData();
        formData.append('file', file);

        if (options?.priorityKeywords) {
            formData.append('priority_keywords', options.priorityKeywords);
        }
        if (options?.targetCompanies) {
            formData.append('target_companies', options.targetCompanies);
        }
        if (options?.negativeKeywords) {
            formData.append('negative_keywords', options.negativeKeywords);
        }

        return this.request('/api/parse/upload-extract-score', {
            method: 'POST',
            body: formData,
        });
    }

    async uploadFile(file: File): Promise<{ filename: string; file_size: number; file_type: string; message: string }> {
        const formData = new FormData();
        formData.append('file', file);

        return this.request('/api/parse/upload', {
            method: 'POST',
            body: formData,
        });
    }

    // ============================================================
    // Queue Endpoints
    // ============================================================

    async getQueueStatus(): Promise<QueueStatus> {
        return this.request('/api/queue/status');
    }

    async getQueueStats(): Promise<QueueStats> {
        return this.request('/api/queue/stats');
    }

    async getTodayScheduled(): Promise<QueueItem[]> {
        return this.request('/api/queue/today');
    }

    async getRecentActivity(limit: number = 10): Promise<QueueItem[]> {
        return this.request(`/api/queue/recent?limit=${limit}`);
    }

    async addToQueue(request: AddToQueueRequest): Promise<AddToQueueResponse> {
        return this.request('/api/queue/add', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(request),
        });
    }

    async pauseQueue(): Promise<{ status: string; message: string }> {
        return this.request('/api/queue/pause', { method: 'POST' });
    }

    async resumeQueue(): Promise<{ status: string; message: string }> {
        return this.request('/api/queue/resume', { method: 'POST' });
    }

    async cancelQueueItem(itemId: string): Promise<{ status: string; item_id: string }> {
        return this.request(`/api/queue/${itemId}`, { method: 'DELETE' });
    }

    async populateDemoData(count: number = 25): Promise<{ message: string; scheduled: number; estimated_days: number }> {
        return this.request(`/api/queue/demo/populate?count=${count}`, { method: 'POST' });
    }

    // ============================================================
    // Scoring Endpoints
    // ============================================================

    async getTitleTiers(): Promise<{ tiers: { name: string; base_score: number; description: string }[] }> {
        return this.request('/api/scoring/title-tiers');
    }

    // ============================================================
    // LinkedIn Profile Matching
    // ============================================================

    async searchLinkedInProfile(
        name: string,
        title?: string,
        company?: string,
        location?: string
    ): Promise<{
        found: boolean;
        linkedin_url?: string;
        confidence: number;
        profile_name?: string;
        profile_headline?: string;
        name_match: boolean;
        title_match: boolean;
        company_match: boolean;
    }> {
        return this.request('/api/linkedin/search', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, title, company, location }),
        });
    }

    async searchLinkedInProfilesBatch(
        contacts: { name: string; title?: string; company?: string; location?: string }[]
    ): Promise<{
        total: number;
        found: number;
        not_found: number;
        results: {
            found: boolean;
            linkedin_url?: string;
            confidence: number;
            profile_name?: string;
        }[];
    }> {
        return this.request('/api/linkedin/search/batch', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ contacts }),
        });
    }

    // ============================================================
    // LinkedIn Automation
    // ============================================================

    async getAutomationStatus(): Promise<{
        playwright_available: boolean;
        logged_in: boolean;
        browser_running: boolean;
    }> {
        return this.request('/api/linkedin/automation/status');
    }

    async loginToLinkedIn(email: string, password: string): Promise<{ status: string; message: string }> {
        return this.request('/api/linkedin/automation/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password }),
        });
    }

    async sendConnection(
        linkedinUrl: string,
        note?: string
    ): Promise<{
        status: string;
        linkedin_url: string;
        message: string;
    }> {
        return this.request('/api/linkedin/automation/connect', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ linkedin_url: linkedinUrl, note }),
        });
    }

    async stopAutomation(): Promise<{ status: string; message: string }> {
        return this.request('/api/linkedin/automation/stop', { method: 'POST' });
    }

    async enrichQueueWithLinkedInUrls(): Promise<{ status: string; message: string }> {
        return this.request('/api/linkedin/enrich-queue', { method: 'POST' });
    }
}

// Export singleton instance
export const api = new ApiClient();
export default api;

