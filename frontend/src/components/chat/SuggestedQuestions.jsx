/**
 * Suggested questions. Before the first message they wrap into a block; afterwards (`compact`) they sit
 * in one horizontally scrollable row above the input.
 */
export default function SuggestedQuestions({ questions, onPick, disabled, compact = false }) {
    if (!questions || questions.length === 0) return null;
    return (
        <div
            role="group"
            aria-label="Suggested questions"
            className={compact
                ? 'flex gap-2 overflow-x-auto px-4 pb-1 pt-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden'
                : 'flex flex-wrap gap-2 px-4 pb-2'}
        >
            {questions.map((q) => (
                <button
                    key={q}
                    type="button"
                    disabled={disabled}
                    onClick={() => onPick(q)}
                    className="min-h-11 shrink-0 rounded-full border border-input bg-transparent px-4 py-2 text-left text-sm text-foreground transition-colors hover:bg-accent disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                >
                    {q}
                </button>
            ))}
        </div>
    );
}
