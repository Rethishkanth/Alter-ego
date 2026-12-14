import { useEffect, useRef } from 'react';
import { Skeleton } from '../Skeleton';
import MessageBubble from './MessageBubble';

export default function MessageList({ messages, sending, loading = false, emptyState = null, player = null }) {
    const ref = useRef(null);
    const stick = useRef(true);

    function onScroll() {
        const el = ref.current;
        if (!el) return;
        stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
    }

    useEffect(() => {
        const el = ref.current;
        if (el && stick.current) el.scrollTop = el.scrollHeight;
    }, [messages, sending]);

    return (
        <div
            ref={ref}
            onScroll={onScroll}
            role="log"
            aria-live="polite"
            aria-label="Conversation"
            className="min-h-0 flex-1 overflow-y-auto"
        >
            <div className="mx-auto w-full max-w-3xl space-y-4 px-4 py-6">
                {loading ? (
                    <div className="space-y-3" aria-busy="true">
                        <Skeleton className="h-12 w-2/3" />
                        <Skeleton className="ml-auto h-10 w-1/2" />
                        <Skeleton className="h-16 w-3/4" />
                    </div>
                ) : null}
                {!loading && messages.length === 0 ? emptyState : null}
                {messages.map((m) => <MessageBubble key={m.id} message={m} player={player} />)}
                {sending ? (
                    <p className="inline-flex items-center gap-2 rounded-lg rounded-bl-sm border border-border bg-card px-4 py-3 text-sm text-muted-foreground">
                        <span aria-hidden="true" className="h-2 w-2 shrink-0 rounded-full bg-signal" />
                        Your twin is thinking...
                    </p>
                ) : null}
            </div>
        </div>
    );
}
