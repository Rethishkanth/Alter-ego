import { useEffect, useState } from 'react';
import { Check } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { getReady, retryJob } from '../api/endpoints';
import { PageSkeleton } from '../components/Skeleton';
import SkipLink from '../components/ui/SkipLink';
import { FOCUS } from '../components/ui/focus';
import { useJob } from '../hooks/useJob';
import { useSession } from '../session/useSession';

const STAGES = [
    { key: 'tagging', label: 'Reading your titles', hint: 'Sorting each video by topic and mood' },
    { key: 'embedding', label: 'Making them searchable', hint: 'So you can ask about anything you watched' },
    { key: 'profiling', label: 'Getting to know you', hint: 'Your habits, favourites and Wrapped' },
];

const SHELL = 'mx-auto flex min-h-[100dvh] w-full max-w-[1600px] flex-col justify-center gap-8 overflow-x-clip px-6 py-10 sm:px-8 lg:px-12';
const PRIMARY = `inline-flex min-h-11 items-center rounded-lg bg-primary px-6 text-sm font-medium text-primary-foreground transition-colors hover:bg-neutral-800 ${FOCUS}`;

export default function ProcessingPage() {
    const navigate = useNavigate();
    const { latestJobId, loading, refresh } = useSession();
    const { job, error, restart } = useJob(latestJobId);
    const [warming, setWarming] = useState(false);
    const [retryError, setRetryError] = useState(null);
    const active = !job || job.status === 'queued' || job.status === 'running';

    useEffect(() => {
        if (job?.status === 'ready') {
            refresh().then(() => navigate('/chat', { replace: true }));
        }
    }, [job?.status, navigate, refresh]);

    useEffect(() => {
        if (!active) return undefined;
        let cancelled = false;
        const check = () => getReady()
            .then((r) => { if (!cancelled) setWarming(r.llm === 'warming'); })
            .catch(() => { if (!cancelled) setWarming(false); });
        check();
        const id = setInterval(check, 5000);
        return () => { cancelled = true; clearInterval(id); };
    }, [active]);

    if (loading) return <PageSkeleton label="Loading your analysis" />;
    if (!latestJobId) {
        return (
            <>
                <SkipLink />
                <main id="main" className={SHELL}>
                    <h1 className="display text-[18vw] md:text-[10vw] 2xl:text-[9rem]">No analysis yet</h1>
                    <p className="max-w-md text-lg leading-relaxed text-muted-foreground">Your twin needs a watch history to be born.</p>
                    <Link to="/" className={`${PRIMARY} w-fit`}>
                        Upload your Takeout
                    </Link>
                </main>
            </>
        );
    }

    async function onRetry() {
        setRetryError(null);
        try {
            await retryJob(latestJobId);
            await refresh();
            restart();
        } catch (err) {
            setRetryError(err);
        }
    }

    const currentIndex = Math.max(0, STAGES.findIndex((s) => s.key === job?.stage));
    const progress = Math.round(Math.min(1, Math.max(0, job?.progress ?? 0)) * 100);

    return (
        <>
            <SkipLink />
            <main id="main" className={SHELL}>
                <div className="space-y-4">
                    <h1 className="display text-[19vw] md:text-[11vw] 2xl:text-[10rem]">Building your twin</h1>
                    <p className="max-w-md text-lg leading-relaxed text-muted-foreground">
                        Everything happens on this computer. It usually takes a minute or two.
                    </p>
                </div>
                {job?.status === 'failed' ? (
                    <div role="alert" className="w-full max-w-2xl space-y-4 rounded-xl border border-destructive bg-card p-6">
                        <p>{job.error?.message ?? 'Something went wrong while analysing your history.'}</p>
                        {retryError ? <p className="text-sm">{retryError.message}</p> : null}
                        <div className="flex flex-wrap items-center gap-3">
                            <button type="button" onClick={onRetry} className={PRIMARY}>
                                Retry
                            </button>
                            <Link to="/" className={`inline-flex min-h-11 items-center rounded-lg border border-input px-6 text-sm transition-colors hover:bg-accent ${FOCUS}`}>Upload a different file</Link>
                        </div>
                    </div>
                ) : (
                    <>
                        <ol className="w-full max-w-2xl border-t border-foreground">
                            {STAGES.map((s, i) => {
                                const done = i < currentIndex;
                                const now = i === currentIndex;
                                return (
                                    <li
                                        key={s.key}
                                        aria-current={now ? 'step' : undefined}
                                        className="flex items-start gap-4 border-b border-border py-4"
                                    >
                                        <span aria-hidden="true" className="flex h-6 w-8 shrink-0 items-center text-sm tabular-nums text-muted-foreground">
                                            {done ? <Check size={16} strokeWidth={1.5} className="text-foreground" /> : `0${i + 1}`}
                                        </span>
                                        <span className="min-w-0">
                                            <span className={`block text-base ${now ? 'font-medium text-foreground' : done ? 'text-foreground' : 'text-muted-foreground'}`}>
                                                <span className="sr-only">{done ? 'Done: ' : now ? 'Now: ' : 'Next: '}</span>
                                                {s.label}
                                            </span>
                                            <span className="block text-sm text-muted-foreground">{s.hint}</span>
                                        </span>
                                    </li>
                                );
                            })}
                        </ol>
                        <div
                            role="progressbar"
                            aria-valuemin={0}
                            aria-valuemax={100}
                            aria-valuenow={progress}
                            aria-label="Analysis progress"
                            className="h-1 w-full max-w-2xl overflow-hidden rounded-sm bg-muted"
                        >
                            <div className="h-full origin-left bg-primary transition-transform duration-500" style={{ width: '100%', transform: `scaleX(${progress / 100})` }} />
                        </div>
                        <p className="text-sm text-muted-foreground">{job?.message ?? 'Starting...'}</p>
                        {warming ? (
                            <p className="text-sm">Waking up the model. The first run can take about 2 minutes.</p>
                        ) : null}
                        {error ? (
                            <p role="alert" className="text-sm">
                                {error.code === 'NETWORK' || error.code === 'TIMEOUT'
                                    ? 'Is the backend running on 127.0.0.1:8000? Still trying...'
                                    : error.message}
                            </p>
                        ) : null}
                    </>
                )}
            </main>
        </>
    );
}
