import { useState } from 'react';
import { ChevronDown } from 'lucide-react';

const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;
const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background';

export default function CitationsDrawer({ citations }) {
    const [open, setOpen] = useState(false);
    if (!citations || citations.length === 0) return null;
    return (
        <div className="text-xs">
            <button
                type="button"
                className={`-my-2 inline-flex min-h-11 items-center gap-1 rounded px-1 text-muted-foreground transition-colors hover:text-foreground ${FOCUS}`}
                aria-expanded={open}
                onClick={() => setOpen((v) => !v)}
            >
                {open ? 'Hide sources' : `Show sources (${citations.length})`}
                <ChevronDown
                    size={14}
                    strokeWidth={1.5}
                    aria-hidden="true"
                    className={`transition-transform duration-200 ${open ? 'rotate-180' : ''}`}
                />
            </button>
            {open ? (
                <ul className="mt-3 divide-y divide-border rounded-lg border border-border bg-background">
                    {citations.map((c, i) => (
                        <li key={`${c.video_id ?? 'x'}-${i}`} className="px-3 py-2 leading-snug">
                            {c.video_id && VIDEO_ID.test(c.video_id) ? (
                                <a
                                    href={`https://www.youtube.com/watch?v=${c.video_id}`}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className={`rounded text-foreground underline underline-offset-2 ${FOCUS}`}
                                >
                                    {c.title}
                                </a>
                            ) : (
                                <span className="text-foreground">{c.title}</span>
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
