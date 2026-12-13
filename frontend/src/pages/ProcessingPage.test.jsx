import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const sessionValue = { latestJobId: null, loading: false, refresh: vi.fn() };
const jobValue = { job: null, error: null, restart: vi.fn() };

vi.mock('../api/endpoints', () => ({
    getReady: vi.fn(() => Promise.resolve({ llm: 'ready' })),
    retryJob: vi.fn(() => Promise.resolve({})),
}));
vi.mock('../hooks/useJob', () => ({ useJob: () => jobValue }));
vi.mock('../session/useSession', () => ({ useSession: () => sessionValue }));

import { retryJob } from '../api/endpoints';
import ProcessingPage from './ProcessingPage';

function renderPage() {
    return render(<MemoryRouter><ProcessingPage /></MemoryRouter>);
}

describe('ProcessingPage', () => {
    beforeEach(() => {
        sessionValue.latestJobId = null;
        sessionValue.loading = false;
        sessionValue.refresh = vi.fn(() => Promise.resolve());
        jobValue.job = null;
        jobValue.restart = vi.fn();
        retryJob.mockClear();
    });

    it('failed job shows retry button', async () => {
        sessionValue.latestJobId = 'job-1';
        jobValue.job = { status: 'failed', error: { message: 'The model was not reachable.' } };
        renderPage();
        expect(screen.getByText('The model was not reachable.')).toBeTruthy();
        fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
        expect(retryJob).toHaveBeenCalledWith('job-1');
        expect(screen.getByRole('link', { name: 'Upload a different file' })).toBeTruthy();
    });

    it('empty state links to upload', () => {
        renderPage();
        expect(screen.getByText('No analysis yet')).toBeTruthy();
        const link = screen.getByRole('link', { name: 'Upload your Takeout' });
        expect(link.getAttribute('href')).toBe('/');
    });
});
