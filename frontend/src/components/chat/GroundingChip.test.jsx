import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import GroundingChip from './GroundingChip';

describe('GroundingChip', () => {
    it('renders label for each grounding', () => {
        const cases = [
            ['strong', 3, 'Based on 3 videos'],
            ['weak', 0, 'Loose match'],
            ['none', 0, 'Not in your history'],
            ['exact', 0, 'From your stats'],
        ];
        for (const [grounding, count, label] of cases) {
            const { unmount } = render(<GroundingChip grounding={grounding} count={count} />);
            expect(screen.getByText(label)).toBeTruthy();
            unmount();
        }
    });

    it('renders no chip for replies that make no claim about the history', () => {
        const { container } = render(<GroundingChip grounding="n/a" count={0} />);
        expect(container.firstChild).toBeNull();
    });
});
