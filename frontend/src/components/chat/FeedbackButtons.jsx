import { useState } from 'react';
import { ThumbsDown, ThumbsUp } from 'lucide-react';
import { sendFeedback } from '../../api/endpoints';

const BUTTON = '-my-2 inline-flex h-11 w-11 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background';

export default function FeedbackButtons({ messageId }) {
    const [voted, setVoted] = useState(null);
    const [busy, setBusy] = useState(false);
    const [failed, setFailed] = useState(false);

    async function vote(rating) {
        if (voted !== null || busy) return;
        setBusy(true);
        setFailed(false);
        try {
            await sendFeedback({ messageId, rating });
            setVoted(rating);
        } catch {
            setFailed(true);
        } finally {
            setBusy(false);
        }
    }

    return (
        <div className="flex items-center">
            <button
                type="button"
                aria-label="Good answer"
                aria-pressed={voted === 1}
                disabled={voted !== null || busy}
                onClick={() => vote(1)}
                className={`${BUTTON} ${voted === 1 ? 'text-foreground' : ''}`}
            >
                <ThumbsUp size={16} strokeWidth={1.5} aria-hidden="true" />
            </button>
            <button
                type="button"
                aria-label="Bad answer"
                aria-pressed={voted === -1}
                disabled={voted !== null || busy}
                onClick={() => vote(-1)}
                className={`${BUTTON} ${voted === -1 ? 'text-foreground' : ''}`}
            >
                <ThumbsDown size={16} strokeWidth={1.5} aria-hidden="true" />
            </button>
            {voted !== null ? <span className="ml-1 text-xs text-muted-foreground">Thanks</span> : null}
            {failed ? <span className="ml-1 text-xs text-muted-foreground">Could not save feedback.</span> : null}
        </div>
    );
}
