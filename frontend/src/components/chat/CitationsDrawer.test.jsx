import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import CitationsDrawer from './CitationsDrawer';

describe('CitationsDrawer', () => {
    it('links only valid 11-char ids', () => {
        const citations = [
            { video_id: 'yD8UcRylSmv', title: 'Good one', channel: 'A', watch_count: 2 },
            { video_id: 'bad id!', title: 'Bad one', channel: 'B', watch_count: 1 },
            { video_id: null, title: 'No id', channel: null, watch_count: null },
        ];
        render(<CitationsDrawer citations={citations} />);
        fireEvent.click(screen.getByRole('button'));
        const good = screen.getByText('Good one');
        expect(good.tagName).toBe('A');
        expect(good.getAttribute('href')).toBe('https://www.youtube.com/watch?v=yD8UcRylSmv');
        expect(good.getAttribute('rel')).toBe('noopener noreferrer');
        expect(screen.getByText('Bad one').tagName).not.toBe('A');
        expect(screen.getByText('No id').tagName).not.toBe('A');
    });
});
