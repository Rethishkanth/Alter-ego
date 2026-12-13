import { useState } from 'react';

const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;

export default function CitationsDrawer({ citations }) {
    const [open, setOpen] = useState(false);
    if (!citations || citations.length === 0) return null;
    return (
        <div className="mt-2 text-xs">
            <button
                type="button"
                className="rounded underline text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                aria-expanded={open}
                onClick={() => setOpen((v) => !v)}
            >
                {open ? 'Hide sources' : `Show sources (${citations.length})`}
            </button>
            {open ? (
                <ul className="mt-1 space-y-1">
                    {citations.map((c, i) => (
                        <li key={`${c.video_id ?? 'x'}-${i}`}>
                            {c.video_id && VIDEO_ID.test(c.video_id) ? (
                                <a
                                    href={`https://www.youtube.com/watch?v=${c.video_id}`}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="rounded underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                                >
                                    {c.title}
                                </a>
                            ) : (
                                <span>{c.title}</span>
                            )}
                            {c.channel ? <span className="text-muted-foreground"> by {c.channel}</span> : null}
                            {c.watch_count ? <span className="text-muted-foreground"> (watched {c.watch_count}x)</span> : null}
                        </li>
                    ))}
                </ul>
            ) : null}
        </div>
    );
}
