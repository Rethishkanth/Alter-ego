import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../api/endpoints', () => ({
    getScorecard: vi.fn(),
    downloadScorecardPng: vi.fn(),
}));

import { downloadScorecardPng, getScorecard } from '../api/endpoints';
import WrappedPage from './WrappedPage';

const SCORECARD = {
    archetype: { key: 'comfort_rewatcher', name: 'The Comfort Rewatcher', tagline: 'Favourites still work.', trait: null },
    metrics: {},
    headline: 'Wrapped, made locally',
    captions_source: 'llm',
    slides: [
        { key: 'intro', data: { events: 151, span_days: 91 }, line: '151 videos opened in 91 days.' },
        { key: 'night_owl', data: { night_pct: 32, peak_hour: 7 }, line: '32% of your watching happens after 10 pm.' },
        {
            key: 'archetype',
            data: { key: 'comfort_rewatcher', name: 'The Comfort Rewatcher', tagline: 'Favourites still work.', trait: null },
            line: 'You are The Comfort Rewatcher.',
        },
    ],
};

function renderPage() {
    return render(<MemoryRouter><WrappedPage /></MemoryRouter>);
}

describe('WrappedPage', () => {
    beforeEach(() => {
        getScorecard.mockReset();
        downloadScorecardPng.mockReset();
        getScorecard.mockResolvedValue(SCORECARD);
    });

    afterEach(() => {
        vi.restoreAllMocks();
        vi.unstubAllGlobals();
    });

    it('renders slides from scorecard', async () => {
        renderPage();
        expect(await screen.findByText('151 videos opened in 91 days.')).toBeTruthy();
        expect(screen.getByText('Wrapped, made locally')).toBeTruthy();
        fireEvent.click(screen.getByLabelText('Next slide'));
        expect(await screen.findByText('32% of your watching happens after 10 pm.')).toBeTruthy();
        fireEvent.keyDown(window, { key: 'ArrowRight' });
        expect(await screen.findByText('You are The Comfort Rewatcher.')).toBeTruthy();
        expect(screen.getByLabelText('Download image')).toBeTruthy();
        fireEvent.keyDown(window, { key: 'ArrowLeft' });
        expect(await screen.findByText('32% of your watching happens after 10 pm.')).toBeTruthy();
    });

    it('download button requests the png and creates an object URL', async () => {
        downloadScorecardPng.mockResolvedValue(new Uint8Array([137, 80, 78, 71]).buffer);
        const createObjectURL = vi.fn(() => 'blob:test');
        const revokeObjectURL = vi.fn();
        vi.stubGlobal('URL', Object.assign(URL, { createObjectURL, revokeObjectURL }));
        const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

        renderPage();
        await screen.findByText('151 videos opened in 91 days.');
        fireEvent.keyDown(window, { key: 'ArrowRight' });
        fireEvent.keyDown(window, { key: 'ArrowRight' });
        fireEvent.click(await screen.findByLabelText('Download image'));

        await waitFor(() => expect(createObjectURL).toHaveBeenCalledTimes(1));
        expect(downloadScorecardPng).toHaveBeenCalledTimes(1);
        expect(createObjectURL.mock.calls[0][0]).toBeInstanceOf(Blob);
        expect(click).toHaveBeenCalledTimes(1);
        await waitFor(() => expect(revokeObjectURL).toHaveBeenCalledWith('blob:test'));
    });
});
