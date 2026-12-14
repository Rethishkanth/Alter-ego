import { useCallback, useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ChevronLeft, ChevronRight, Download, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { downloadScorecardPng, getScorecard } from '../api/endpoints';
import { Skeleton } from '../components/Skeleton';
import Credit from '../components/ui/Credit';
import SkipLink from '../components/ui/SkipLink';
import { FOCUS } from '../components/ui/focus';

/** Focus ring that follows the slide's own ink and background, so it is visible on light and black slides. */
const SLIDE_FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[color:var(--w-ink)] focus-visible:ring-offset-2 focus-visible:ring-offset-[color:var(--w-bg)]';
const SWIPE_PX = 48;

const BIG = {
    intro: (d) => (Number.isFinite(Number(d.events)) ? Number(d.events).toLocaleString('en-US') : String(d.events)),
    top_categories: (d) => d.categories?.[0]?.label ?? 'Everything',
    night_owl: (d) => `${d.night_pct}%`,
    binge: (d) => String(d.longest_binge),
    streak: (d) => String(d.longest_streak_days),
    loyalty_or_explorer: (d) => (d.variant === 'loyalty' ? `${d.loyalty_pct}%` : String(d.unique_channels)),
    mood_mix: (d) => d.moods?.[0]?.key ?? 'Mixed',
    rewatch: (d) => d.title ?? `${d.watch_count} times`,
    archetype: (d) => d.name,
};

/** One short label above each big figure (sentence case, quiet). */
const KICKER = {
    intro: 'Videos watched',
    top_categories: 'Your top topic',
    night_owl: 'Late-night share',
    binge: 'Longest binge',
    streak: 'Longest streak',
    loyalty_or_explorer: 'Loyalty or curiosity',
    mood_mix: 'Your main mood',
    rewatch: 'Most rewatched',
    archetype: 'Your archetype',
};

/**
 * Poster pages alternate light grey steps and black. Each theme is [page, ink, secondary text, hairline, track].
 * Secondary text is at least 7:1 on its page.
 */
const LIGHT_STEPS = ['#EDEDED', '#D9D9D9'];
function themeFor(index) {
    if (index % 2 === 1) {
        return { dark: true, bg: '#0A0A0A', ink: '#F2F2F2', sub: '#B8B8B8', rule: 'rgba(242,242,242,0.35)', track: 'rgba(242,242,242,0.2)' };
    }
    return { dark: false, bg: LIGHT_STEPS[(index / 2) % 2], ink: '#0A0A0A', sub: '#333333', rule: 'rgba(10,10,10,0.4)', track: 'rgba(10,10,10,0.15)' };
}

/** Short figures get giant type, bounded by both width and height; long names step down so they never overflow. */
function bigSize(text) {
    const n = String(text ?? '').length;
    if (n <= 3) return 'clamp(7rem, min(58vw, 46dvh), 34rem)';
    if (n <= 4) return 'clamp(6rem, min(46vw, 44dvh), 30rem)';
    if (n <= 6) return 'clamp(5rem, min(33vw, 42dvh), 24rem)';
    if (n <= 9) return 'clamp(4rem, min(23vw, 38dvh), 18rem)';
    if (n <= 14) return 'clamp(3rem, min(14vw, 30dvh), 11rem)';
    if (n <= 24) return 'clamp(2.75rem, min(10vw, 26dvh), 8.5rem)';
    return 'clamp(2rem, 6vw, 4.5rem)';
}

function Bars({ rows }) {
    return (
        <ul className="w-full max-w-md space-y-3">
            {rows.map((r) => (
                <li key={r.label} className="space-y-1">
                    <div className="flex items-baseline justify-between gap-3 text-sm text-[color:var(--w-sub)]">
                        <span className="min-w-0 [overflow-wrap:anywhere]">{r.label}</span>
                        <span className="tabular-nums">{r.pct}%</span>
                    </div>
                    <div className="h-1 overflow-hidden rounded-sm bg-[color:var(--w-track)]" aria-hidden="true">
                        <div
                            className="h-full w-full origin-left bg-[color:var(--w-ink)] transition-transform duration-500 ease-[cubic-bezier(0.22,1,0.36,1)]"
                            style={{ transform: `scaleX(${Math.min(100, Math.max(0, r.pct)) / 100})` }}
                        />
                    </div>
                </li>
            ))}
        </ul>
    );
}

function Detail({ slide }) {
    const d = slide.data;
    if (slide.key === 'top_categories') {
        return <Bars rows={(d.categories ?? []).map((c) => ({ label: c.label, pct: c.pct }))} />;
    }
    if (slide.key === 'mood_mix') {
        return <Bars rows={(d.moods ?? []).map((m) => ({ label: m.key, pct: m.pct }))} />;
    }
    if (slide.key === 'rewatch' && d.title) {
        return <p className="text-sm text-[color:var(--w-sub)]">Watched {d.watch_count} times (only you can see this title)</p>;
    }
    if (slide.key === 'archetype') {
        return (
            <div className="space-y-1 text-base text-[color:var(--w-sub)]">
                <p>{d.tagline}</p>
                {d.trait ? <p className="text-sm">Also: {d.trait.name}</p> : null}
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
    const direction = useRef(1);
    const touch = useRef(null);
    const swiped = useRef(false);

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
        setIndex((i) => {
            const next = Math.min(Math.max(i + delta, 0), Math.max(total - 1, 0));
            if (next !== i) direction.current = delta > 0 ? 1 : -1;
            return next;
        });
    }, [total]);

    useEffect(() => {
        function onKey(event) {
            if (event.key === 'ArrowRight') go(1);
            else if (event.key === 'ArrowLeft') go(-1);
        }
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
    }, [go]);

    function onPointerDown(event) {
        if (event.pointerType === 'mouse') return;
        touch.current = { x: event.clientX, y: event.clientY };
    }

    function onPointerUp(event) {
        const start = touch.current;
        touch.current = null;
        if (!start) return;
        const dx = event.clientX - start.x;
        const dy = event.clientY - start.y;
        if (Math.abs(dx) >= SWIPE_PX && Math.abs(dx) > Math.abs(dy)) {
            swiped.current = true;
            setTimeout(() => { swiped.current = false; }, 350);
            go(dx < 0 ? 1 : -1);
        }
    }

    function tap(delta) {
        if (swiped.current) return;
        go(delta);
    }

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

    const shell = 'mx-auto flex min-h-[100dvh] w-full max-w-[1600px] flex-col justify-center gap-6 overflow-x-clip px-6 py-10 sm:px-8 lg:px-12';
    const backLink = `inline-flex min-h-11 items-center rounded px-1 text-sm underline underline-offset-4 ${FOCUS}`;
    const primary = `inline-flex min-h-11 items-center rounded-lg bg-primary px-6 text-sm font-medium text-primary-foreground transition-colors hover:bg-neutral-800 ${FOCUS}`;

    if (error) {
        const notReady = error.code === 'NOT_READY';
        return (
            <>
                <SkipLink />
                <main id="main" className={shell}>
                    <h1 className="display text-[16vw] md:text-[8vw] 2xl:text-[7rem]">
                        {notReady ? 'Your Wrapped needs a finished analysis' : 'Your Wrapped hit a snag'}
                    </h1>
                    <p role="alert" className="max-w-xl text-lg text-muted-foreground">{error.message}</p>
                    <div className="flex flex-wrap items-center gap-3">
                        {!notReady && error.retryable ? (
                            <button type="button" onClick={onRetry} className={primary}>
                                Retry
                            </button>
                        ) : null}
                        <Link to={notReady ? '/' : '/chat'} className={backLink}>
                            {notReady ? 'Upload your Takeout' : 'Back to chat'}
                        </Link>
                    </div>
                </main>
            </>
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
            <>
                <SkipLink />
                <main id="main" className={shell}>
                    <h1 className="display text-[16vw] md:text-[8vw] 2xl:text-[7rem]">Your Wrapped needs a finished analysis</h1>
                    <Link to="/" className={backLink}>Upload your Takeout</Link>
                </main>
            </>
        );
    }

    const slide = card.slides[index];
    const isLast = index === total - 1;
    const theme = themeFor(index);
    const big = BIG[slide.key]?.(slide.data);
    const dir = direction.current;
    const variants = reduceMotion
        ? { enter: { opacity: 1 }, center: { opacity: 1 }, exit: { opacity: 1 } }
        : {
            enter: { opacity: 0, x: 48 * dir },
            center: { opacity: 1, x: 0 },
            exit: { opacity: 0, x: -32 * dir },
        };

    return (
        <main
            id="main"
            className="relative flex h-[100dvh] w-full flex-col overflow-hidden transition-colors duration-500"
            style={{
                backgroundColor: theme.bg,
                color: theme.ink,
                touchAction: 'pan-y',
                '--w-bg': theme.bg,
                '--w-ink': theme.ink,
                '--w-sub': theme.sub,
                '--w-rule': theme.rule,
                '--w-track': theme.track,
            }}
            onPointerDown={onPointerDown}
            onPointerUp={onPointerUp}
            onPointerCancel={() => { touch.current = null; }}
        >
            <a href="#slide" className={`skip-link !bg-[color:var(--w-ink)] !text-[color:var(--w-bg)] ${SLIDE_FOCUS}`}>Skip to slide</a>
            <header className="relative z-20 px-4 pt-3 sm:px-8 sm:pt-5">
                <div
                    role="progressbar"
                    aria-label="Wrapped progress"
                    aria-valuemin={1}
                    aria-valuemax={total}
                    aria-valuenow={index + 1}
                    aria-valuetext={`Slide ${index + 1} of ${total}`}
                    className="flex gap-1 py-3"
                >
                    {card.slides.map((s, i) => (
                        <span
                            key={s.key}
                            data-testid="progress-segment"
                            data-active={i === index ? 'true' : undefined}
                            className="h-1 min-w-0 flex-1 transition-colors duration-300"
                            style={{ backgroundColor: i <= index ? theme.ink : theme.track }}
                        />
                    ))}
                </div>
                <div className="flex items-center justify-between gap-3">
                    <h1 className="min-w-0 text-sm leading-snug text-[color:var(--w-sub)]">{card.headline}</h1>
                    <div className="flex shrink-0 items-center gap-3">
                        <span className="text-sm tabular-nums text-[color:var(--w-sub)]">{index + 1} / {total}</span>
                        <Link
                            to="/chat"
                            className={`inline-flex min-h-11 items-center gap-1.5 rounded px-2 text-sm underline underline-offset-4 ${SLIDE_FOCUS}`}
                        >
                            <X size={16} strokeWidth={1.5} aria-hidden="true" />
                            Back to chat
                        </Link>
                    </div>
                </div>
            </header>

            <div className="absolute inset-0 z-0 flex">
                <button
                    type="button"
                    aria-label="Previous slide"
                    onClick={() => tap(-1)}
                    disabled={index === 0}
                    className={`group flex w-1/3 items-center justify-start px-3 pt-24 disabled:cursor-default sm:px-6 ${SLIDE_FOCUS} focus-visible:ring-inset`}
                >
                    <span className="hidden h-11 w-11 items-center justify-center rounded-lg border border-[color:var(--w-rule)] opacity-0 transition-opacity duration-200 group-hover:opacity-100 group-focus-visible:opacity-100 group-disabled:hidden md:flex">
                        <ChevronLeft size={20} strokeWidth={1.5} aria-hidden="true" />
                    </span>
                </button>
                <button
                    type="button"
                    aria-label="Next slide"
                    onClick={() => tap(1)}
                    disabled={isLast}
                    className={`group flex w-2/3 items-center justify-end px-3 pt-24 disabled:cursor-default sm:px-6 ${SLIDE_FOCUS} focus-visible:ring-inset`}
                >
                    <span className="hidden h-11 w-11 items-center justify-center rounded-lg border border-[color:var(--w-rule)] opacity-0 transition-opacity duration-200 group-hover:opacity-100 group-focus-visible:opacity-100 group-disabled:hidden md:flex">
                        <ChevronRight size={20} strokeWidth={1.5} aria-hidden="true" />
                    </span>
                </button>
            </div>

            <div id="slide" tabIndex={-1} className="pointer-events-none relative z-10 flex min-h-0 w-full flex-1 flex-col px-4 pb-4 pt-2 focus:outline-none sm:px-8">
                <AnimatePresence mode="wait" custom={dir} initial={false}>
                    <motion.section
                        key={slide.key}
                        aria-live="polite"
                        aria-label={`Slide ${index + 1} of ${total}`}
                        className="flex min-h-0 min-w-0 flex-1 flex-col justify-between gap-4"
                        variants={variants}
                        initial="enter"
                        animate="center"
                        exit="exit"
                        transition={{ duration: reduceMotion ? 0 : 0.38, ease: [0.22, 1, 0.36, 1] }}
                    >
                        <p className="w-full border-t border-[color:var(--w-rule)] pt-2 text-sm text-[color:var(--w-sub)]">{KICKER[slide.key] ?? 'Wrapped'}</p>
                        <div className="flex min-w-0 flex-col items-start gap-3 sm:gap-5">
                            <p
                                data-testid="slide-big"
                                className="display max-w-full tabular-nums [overflow-wrap:anywhere]"
                                style={{ fontSize: bigSize(big), lineHeight: 0.88 }}
                            >
                                {big}
                            </p>
                            <p className="max-w-3xl text-xl leading-snug [overflow-wrap:anywhere] sm:text-2xl lg:text-3xl">{slide.line}</p>
                            <Detail slide={slide} />
                            {isLast ? (
                                <div className="pointer-events-auto space-y-2 pt-2">
                                    <button
                                        type="button"
                                        onClick={onDownload}
                                        disabled={downloading}
                                        aria-label="Download image"
                                        className={`inline-flex min-h-12 items-center gap-2 rounded-lg bg-[color:var(--w-ink)] px-6 text-sm font-medium text-[color:var(--w-bg)] transition-opacity hover:opacity-90 disabled:opacity-60 ${SLIDE_FOCUS}`}
                                    >
                                        <Download size={18} strokeWidth={1.5} aria-hidden="true" />
                                        {downloading ? 'Preparing...' : 'Download image'}
                                    </button>
                                    {downloadError ? <p role="alert" className="text-sm">{downloadError.message}</p> : null}
                                </div>
                            ) : null}
                        </div>
                        <div className="flex items-end justify-between gap-4 border-t border-[color:var(--w-rule)] pt-2">
                            <Credit tone={theme.dark ? 'dark' : 'light'} className={theme.dark ? '' : '!text-neutral-700'} />
                            <p className="hidden text-xs text-[color:var(--w-sub)] md:block">
                                Click the right side or press the right arrow to continue
                            </p>
                        </div>
                    </motion.section>
                </AnimatePresence>
            </div>
        </main>
    );
}
