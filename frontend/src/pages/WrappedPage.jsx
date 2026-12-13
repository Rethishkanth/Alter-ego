import { useCallback, useEffect, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { downloadScorecardPng, getScorecard } from '../api/endpoints';
import { Skeleton } from '../components/Skeleton';

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background';

const BIG = {
    intro: (d) => String(d.events),
    top_categories: (d) => d.categories?.[0]?.label ?? 'Everything',
    night_owl: (d) => `${d.night_pct}%`,
    binge: (d) => String(d.longest_binge),
    streak: (d) => String(d.longest_streak_days),
    loyalty_or_explorer: (d) => (d.variant === 'loyalty' ? `${d.loyalty_pct}%` : String(d.unique_channels)),
    mood_mix: (d) => d.moods?.[0]?.key ?? 'Mixed',
    rewatch: (d) => d.title ?? `${d.watch_count} times`,
    archetype: (d) => d.name,
};

function Detail({ slide }) {
    const d = slide.data;
    if (slide.key === 'top_categories') {
        return (
            <ul className="space-y-1 text-sm text-muted-foreground">
                {(d.categories ?? []).map((c) => <li key={c.label}>{c.label}: {c.pct}%</li>)}
            </ul>
        );
    }
    if (slide.key === 'mood_mix') {
        return (
            <ul className="space-y-1 text-sm text-muted-foreground">
                {(d.moods ?? []).map((m) => <li key={m.key}>{m.key}: {m.pct}%</li>)}
            </ul>
        );
    }
    if (slide.key === 'rewatch' && d.title) {
        return <p className="text-sm text-muted-foreground">Watched {d.watch_count} times (only you can see this title)</p>;
    }
    if (slide.key === 'archetype') {
        return (
            <div className="space-y-1 text-sm text-muted-foreground">
                <p>{d.tagline}</p>
                {d.trait ? <p>Also: {d.trait.name}</p> : null}
            </div>
        );
    }
    return null;
}

export default function WrappedPage() {
    const reduceMotion = useReducedMotion();
    const [card, setCard] = useState(null);
    const [error, setError] = useState(null);
    const [index, setIndex] = useState(0);
    const [downloading, setDownloading] = useState(false);
    const [downloadError, setDownloadError] = useState(null);

    const [attempt, setAttempt] = useState(0);

    useEffect(() => {
        let cancelled = false;
        setError(null);
        getScorecard()
            .then((data) => { if (!cancelled) setCard(data); })
            .catch((err) => { if (!cancelled) setError(err); });
        return () => { cancelled = true; };
    }, [attempt]);

    function onRetry() {
        setCard(null);
        setAttempt((n) => n + 1);
    }

    const total = card?.slides?.length ?? 0;
    const go = useCallback((delta) => {
        setIndex((i) => Math.min(Math.max(i + delta, 0), Math.max(total - 1, 0)));
    }, [total]);

    useEffect(() => {
        function onKey(event) {
            if (event.key === 'ArrowRight') go(1);
            else if (event.key === 'ArrowLeft') go(-1);
        }
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
    }, [go]);

    async function onDownload() {
        setDownloadError(null);
        setDownloading(true);
        try {
            const bytes = await downloadScorecardPng();
            const url = URL.createObjectURL(new Blob([bytes], { type: 'image/png' }));
            const link = document.createElement('a');
            link.href = url;
            link.download = 'alterego-wrapped.png';
            document.body.appendChild(link);
            link.click();
            link.remove();
            URL.revokeObjectURL(url);
        } catch (err) {
            setDownloadError(err);
        } finally {
            setDownloading(false);
        }
    }

    const shell = 'mx-auto flex min-h-[100dvh] w-full max-w-xl overflow-x-clip flex-col items-center justify-center gap-6 p-6 text-center sm:p-8';
    const backLink = `rounded text-sm text-electric underline ${FOCUS}`;

    if (error) {
        const notReady = error.code === 'NOT_READY';
        return (
            <main className={shell}>
                <h1 className="text-2xl font-semibold tracking-wide">
                    {notReady ? 'Your Wrapped needs a finished analysis' : 'Your Wrapped hit a snag'}
                </h1>
                <p role="alert" className="text-muted-foreground">{error.message}</p>
                <div className="flex flex-wrap justify-center gap-3">
                    {!notReady && error.retryable ? (
                        <button
                            type="button"
                            onClick={onRetry}
                            className={`rounded-md bg-primary px-4 py-2 font-semibold text-primary-foreground ${FOCUS}`}
                        >
                            Retry
                        </button>
                    ) : null}
                    <Link to={notReady ? '/' : '/chat'} className={backLink}>
                        {notReady ? 'Upload your Takeout' : 'Back to chat'}
                    </Link>
                </div>
            </main>
        );
    }
    if (!card) {
        return (
            <main role="status" aria-label="Building your Wrapped" className={shell}>
                <Skeleton className="h-4 w-1/2" />
                <Skeleton className="h-64 w-full" />
                <Skeleton className="h-10 w-2/3" />
            </main>
        );
    }
    if (!card.slides || card.slides.length === 0) {
        return (
            <main className={shell}>
                <h1 className="text-2xl font-semibold tracking-wide">Your Wrapped needs a finished analysis</h1>
                <Link to="/" className={backLink}>Upload your Takeout</Link>
            </main>
        );
    }

    const slide = card.slides[index];
    const isLast = index === total - 1;
    const motionProps = reduceMotion
        ? {}
        : { initial: { opacity: 0, x: 40 }, animate: { opacity: 1, x: 0 }, exit: { opacity: 0, x: -40 } };

    return (
        <main className={shell}>
            <h1 className="text-sm font-semibold tracking-wide text-electric">{card.headline}</h1>
            <AnimatePresence mode="wait">
                <motion.section
                    key={slide.key}
                    aria-live="polite"
                    aria-label={`Slide ${index + 1} of ${total}`}
                    className="flex w-full min-w-0 flex-1 flex-col justify-center space-y-4 rounded-lg border border-border bg-secondary p-6 shadow-glow-pink sm:flex-none sm:p-8"
                    {...motionProps}
                >
                    <p className="text-3xl font-bold text-primary [overflow-wrap:anywhere] sm:text-4xl" data-testid="slide-big">{BIG[slide.key]?.(slide.data)}</p>
                    <p className="text-base [overflow-wrap:anywhere] sm:text-lg">{slide.line}</p>
                    <Detail slide={slide} />
                    {isLast ? (
                        <div className="space-y-2">
                            <button
                                type="button"
                                onClick={onDownload}
                                disabled={downloading}
                                aria-label="Download image"
                                className={`rounded-md bg-primary px-4 py-2 font-semibold text-primary-foreground disabled:opacity-60 ${FOCUS}`}
                            >
                                {downloading ? 'Preparing...' : 'Download image'}
                            </button>
                            {downloadError ? <p role="alert" className="text-sm">{downloadError.message}</p> : null}
                        </div>
                    ) : null}
                </motion.section>
            </AnimatePresence>
            <nav className="flex items-center gap-4" aria-label="Wrapped slides">
                <button
                    type="button"
                    aria-label="Previous slide"
                    onClick={() => go(-1)}
                    disabled={index === 0}
                    className={`rounded-md border border-border px-4 py-2 disabled:opacity-40 ${FOCUS}`}
                >
                    Back
                </button>
                <span className="text-sm text-muted-foreground">{index + 1} / {total}</span>
                <button
                    type="button"
                    aria-label="Next slide"
                    onClick={() => go(1)}
                    disabled={isLast}
                    className={`rounded-md border border-border px-4 py-2 disabled:opacity-40 ${FOCUS}`}
                >
                    Next
                </button>
            </nav>
            <Link to="/chat" className={backLink}>Back to chat</Link>
        </main>
    );
}
