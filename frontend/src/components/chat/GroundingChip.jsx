function groundingLabel(grounding, count = 0) {
    switch (grounding) {
        case 'strong': return `Based on ${count} video${count === 1 ? '' : 's'}`;
        case 'weak': return 'Loose match';
        case 'none': return 'Not in your history';
        case 'exact': return 'From your stats';
        default: return null;
    }
}

export default function GroundingChip({ grounding, count = 0 }) {
    const label = groundingLabel(grounding, count);
    if (!label) return null;
    return (
        <span
            data-grounding={grounding}
            className="inline-block rounded-full border border-border px-2 py-0.5 text-xs text-muted-foreground"
        >
            {label}
        </span>
    );
}
