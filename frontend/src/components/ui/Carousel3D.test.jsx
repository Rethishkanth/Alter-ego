import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const motion = vi.hoisted(() => ({ reduce: false }));
vi.mock('framer-motion', () => ({ useReducedMotion: () => motion.reduce }));

import Carousel3D from './Carousel3D';

const CARDS = [
    { id: 'a', label: 'Alpha', node: <p>Alpha card</p> },
    { id: 'b', label: 'Beta', node: <p>Beta card</p> },
    { id: 'c', label: 'Gamma', node: <p>Gamma card</p> },
];

const active = () => screen.getByTestId('carousel-stage').getAttribute('data-active');

describe('Carousel3D', () => {
    beforeEach(() => {
        motion.reduce = false;
        vi.useFakeTimers();
    });
    afterEach(() => {
        vi.useRealTimers();
    });

    it('steps with the arrow keys on the control bar and wraps around', () => {
        render(<Carousel3D cards={CARDS} label="Demo" />);
        const bar = screen.getByRole('toolbar', { name: /demo controls/i });
        expect(active()).toBe('0');
        fireEvent.keyDown(bar, { key: 'ArrowRight' });
        expect(active()).toBe('1');
        fireEvent.keyDown(bar, { key: 'ArrowLeft' });
        fireEvent.keyDown(bar, { key: 'ArrowLeft' });
        expect(active()).toBe('2');
        fireEvent.keyDown(bar, { key: 'Home' });
        expect(active()).toBe('0');
        fireEvent.keyDown(bar, { key: 'End' });
        expect(active()).toBe('2');
    });

    it('steps with the previous and next buttons and keeps every card in the reading order', () => {
        render(<Carousel3D cards={CARDS} label="Demo" />);
        fireEvent.click(screen.getByRole('button', { name: 'Next card' }));
        expect(active()).toBe('1');
        fireEvent.click(screen.getByRole('button', { name: 'Previous card' }));
        expect(active()).toBe('0');
        expect(screen.getAllByRole('group')).toHaveLength(3);
        expect(screen.getByText('Gamma card')).toBeTruthy();
    });

    it('rotates by itself, and pauses on hover and with the pause button', () => {
        render(<Carousel3D cards={CARDS} label="Demo" />);
        const stage = screen.getByTestId('carousel-stage');
        expect(stage.getAttribute('data-autoplay')).toBe('true');
        act(() => { vi.advanceTimersByTime(6100); });
        expect(active()).toBe('1');

        const region = screen.getByRole('region', { name: 'Demo' });
        fireEvent.mouseEnter(region);
        expect(stage.getAttribute('data-autoplay')).toBe('false');
        act(() => { vi.advanceTimersByTime(20000); });
        expect(active()).toBe('1');
        fireEvent.mouseLeave(region);

        fireEvent.click(screen.getByRole('button', { name: 'Pause rotation' }));
        expect(stage.getAttribute('data-autoplay')).toBe('false');
        act(() => { vi.advanceTimersByTime(20000); });
        expect(active()).toBe('1');
    });

    it('pauses while a control has keyboard focus', () => {
        render(<Carousel3D cards={CARDS} label="Demo" />);
        const next = screen.getByRole('button', { name: 'Next card' });
        fireEvent.focus(next);
        expect(screen.getByTestId('carousel-stage').getAttribute('data-autoplay')).toBe('false');
        act(() => { vi.advanceTimersByTime(20000); });
        expect(active()).toBe('0');
    });

    it('is static under reduced motion: no auto-rotation, no pause button, still steppable', () => {
        motion.reduce = true;
        render(<Carousel3D cards={CARDS} label="Demo" />);
        expect(screen.getByTestId('carousel-stage').getAttribute('data-autoplay')).toBe('false');
        expect(screen.queryByRole('button', { name: /pause rotation/i })).toBeNull();
        act(() => { vi.advanceTimersByTime(60000); });
        expect(active()).toBe('0');
        fireEvent.click(screen.getByRole('button', { name: 'Next card' }));
        expect(active()).toBe('1');
    });
});
