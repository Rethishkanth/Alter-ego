/** The signature: a small muted credit line at the foot of a card or Wrapped slide, like a byline. */
export default function Credit({ tone = 'light', className = '' }) {
    const color = tone === 'dark' ? 'text-neutral-400' : 'text-muted-foreground';
    return <p data-testid="credit" className={`text-xs leading-4 ${color} ${className}`}>— your twin</p>;
}
