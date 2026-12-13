import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../api/endpoints', () => ({ uploadFile: vi.fn() }));
vi.mock('../session/useSession', () => ({
    useSession: () => ({ refresh: vi.fn(), error: null }),
}));

import { uploadFile } from '../api/endpoints';
import LandingPage from './LandingPage';

function renderPage() {
    return render(<MemoryRouter><LandingPage /></MemoryRouter>);
}

describe('LandingPage', () => {
    beforeEach(() => {
        uploadFile.mockReset();
    });

    it('shows takeout how-to panel', () => {
        renderPage();
        expect(screen.getByText('How to get your Takeout')).toBeTruthy();
        expect(screen.getByText(/YouTube and YouTube Music/)).toBeTruthy();
        expect(screen.getByText('JSON')).toBeTruthy();
        expect(screen.getByText('Runs on your computer. Nothing is uploaded to the internet.')).toBeTruthy();
    });

    it('shows JSON help for UNSUPPORTED_FORMAT', async () => {
        const { container } = renderPage();
        const input = container.querySelector('input[type="file"]');
        const file = new File(['not a takeout'], 'notes.txt', { type: 'text/plain' });
        fireEvent.change(input, { target: { files: [file] } });
        const alert = await screen.findByRole('alert');
        await waitFor(() => expect(alert.textContent).toContain('choose JSON'));
        expect(uploadFile).not.toHaveBeenCalled();
    });

    it('drop zone is keyboard focusable', () => {
        const { container } = renderPage();
        const zone = screen.getByRole('button', { name: /upload your takeout/i });
        expect(zone.tabIndex).toBe(0);
        zone.focus();
        expect(document.activeElement).toBe(zone);
        const input = container.querySelector('input[type="file"]');
        const click = vi.spyOn(input, 'click').mockImplementation(() => {});
        fireEvent.keyDown(zone, { key: 'Enter', code: 'Enter' });
        expect(click).toHaveBeenCalledTimes(1);
    });
});
