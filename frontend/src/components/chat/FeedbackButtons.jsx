import { useState } from 'react';
import { ThumbsDown, ThumbsUp } from 'lucide-react';
import { sendFeedback } from '../../api/endpoints';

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
        <div className="mt-2 flex items-center gap-2">
            <button
                type="button"
                aria-label="Good answer"
                disabled={voted !== null || busy}
                onClick={() => vote(1)}
                className="rounded p-1 hover:bg-accent disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
            >
                <ThumbsUp size={14} aria-hidden="true" />
            </button>
            <button
                type="button"
                aria-label="Bad answer"
                disabled={voted !== null || busy}
                onClick={() => vote(-1)}
                className="rounded p-1 hover:bg-accent disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
            >
                <ThumbsDown size={14} aria-hidden="true" />
            </button>
            {failed ? <span className="text-xs text-muted-foreground">Could not save feedback.</span> : null}
        </div>
    );
}
