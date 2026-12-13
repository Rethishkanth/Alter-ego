export default function SuggestedQuestions({ questions, onPick, disabled }) {
    if (!questions || questions.length === 0) return null;
    return (
        <div className="flex flex-wrap gap-2 px-4 pb-2">
            {questions.map((q) => (
                <button
                    key={q}
                    type="button"
                    disabled={disabled}
                    onClick={() => onPick(q)}
                    className="rounded-full border border-electric px-3 py-1 text-xs hover:bg-accent disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                >
                    {q}
                </button>
            ))}
        </div>
    );
}
