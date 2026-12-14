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

describe('WrappedPage navigation', () => {
    beforeEach(() => {
        getScorecard.mockReset();
        getScorecard.mockResolvedValue(SCORECARD);
    });

    it('shows one progress segment per slide and moves the marker as slides change', async () => {
        renderPage();
        await screen.findByText('151 videos opened in 91 days.');
        const bar = screen.getByRole('progressbar', { name: 'Wrapped progress' });
        expect(bar.getAttribute('aria-valuenow')).toBe('1');
        expect(bar.getAttribute('aria-valuemax')).toBe('3');
        expect(screen.getAllByTestId('progress-segment')).toHaveLength(3);
        fireEvent.keyDown(window, { key: 'ArrowRight' });
        expect(await screen.findByText('32% of your watching happens after 10 pm.')).toBeTruthy();
        expect(bar.getAttribute('aria-valuenow')).toBe('2');
        expect(bar.getAttribute('aria-valuetext')).toBe('Slide 2 of 3');
    });

    it('tap zones go forward and back, and the ends are disabled', async () => {
        renderPage();
        await screen.findByText('151 videos opened in 91 days.');
        expect(screen.getByLabelText('Previous slide').disabled).toBe(true);
        fireEvent.click(screen.getByLabelText('Next slide'));
        expect(await screen.findByText('32% of your watching happens after 10 pm.')).toBeTruthy();
        fireEvent.click(screen.getByLabelText('Previous slide'));
        expect(await screen.findByText('151 videos opened in 91 days.')).toBeTruthy();
        fireEvent.keyDown(window, { key: 'ArrowRight' });
        fireEvent.keyDown(window, { key: 'ArrowRight' });
        expect(await screen.findByText('You are The Comfort Rewatcher.')).toBeTruthy();
        expect(screen.getByLabelText('Next slide').disabled).toBe(true);
    });

    it('a horizontal swipe changes slides', async () => {
        const { container } = renderPage();
        await screen.findByText('151 videos opened in 91 days.');
        const main = container.querySelector('main');
        fireEvent.pointerDown(main, { pointerType: 'touch', clientX: 300, clientY: 200 });
        fireEvent.pointerUp(main, { pointerType: 'touch', clientX: 120, clientY: 210 });
        expect(await screen.findByText('32% of your watching happens after 10 pm.')).toBeTruthy();
        fireEvent.pointerDown(main, { pointerType: 'touch', clientX: 100, clientY: 200 });
        fireEvent.pointerUp(main, { pointerType: 'touch', clientX: 260, clientY: 205 });
        expect(await screen.findByText('151 videos opened in 91 days.')).toBeTruthy();
    });

    it('a mostly vertical drag does not change slides', async () => {
        const { container } = renderPage();
        await screen.findByText('151 videos opened in 91 days.');
        const main = container.querySelector('main');
        fireEvent.pointerDown(main, { pointerType: 'touch', clientX: 200, clientY: 100 });
        fireEvent.pointerUp(main, { pointerType: 'touch', clientX: 120, clientY: 400 });
        expect(screen.getByText('151 videos opened in 91 days.')).toBeTruthy();
    });

    it('always offers a link back to the chat', async () => {
        renderPage();
        await screen.findByText('151 videos opened in 91 days.');
        expect(screen.getByRole('link', { name: /back to chat/i }).getAttribute('href')).toBe('/chat');
    });
});
