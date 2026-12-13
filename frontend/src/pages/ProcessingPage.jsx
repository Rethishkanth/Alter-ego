import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { getReady, retryJob } from '../api/endpoints';
import { PageSkeleton } from '../components/Skeleton';
import { useJob } from '../hooks/useJob';
import { useSession } from '../session/useSession';

const STAGES = [
    { key: 'tagging', label: 'Tagging your videos' },
    { key: 'embedding', label: 'Indexing them' },
    { key: 'profiling', label: 'Building your twin' },
];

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
            <main className="mx-auto flex min-h-[100dvh] max-w-xl flex-col items-center justify-center gap-4 p-6 text-center">
                <h1 className="text-2xl font-semibold tracking-wide">No analysis yet</h1>
                <p className="text-muted-foreground">Your twin needs a watch history to be born.</p>
                <Link
                    to="/"
                    className="rounded-md bg-primary px-4 py-2 font-semibold text-primary-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                >
                    Upload your Takeout
                </Link>
            </main>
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
        <main className="mx-auto flex min-h-[100dvh] max-w-xl flex-col items-center justify-center gap-6 p-6 text-center sm:p-8">
            <h1 className="text-3xl font-bold tracking-wide">Building your twin</h1>
            {job?.status === 'failed' ? (
                <div role="alert" className="w-full space-y-4 rounded-lg border border-primary bg-secondary p-6">
                    <p>{job.error?.message ?? 'Something went wrong while analysing your history.'}</p>
                    {retryError ? <p className="text-sm">{retryError.message}</p> : null}
                    <div className="flex flex-wrap justify-center gap-3">
                        <button type="button" onClick={onRetry} className="rounded-md bg-primary px-4 py-2 font-semibold text-primary-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background">
                            Retry
                        </button>
                        <Link to="/" className="rounded-md border border-border px-4 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background">Upload a different file</Link>
                    </div>
                </div>
            ) : (
                <>
                    <ol className="w-full space-y-2 text-left">
                        {STAGES.map((s, i) => (
                            <li
                                key={s.key}
                                aria-current={i === currentIndex ? 'step' : undefined}
                                className={i === currentIndex ? 'text-foreground' : 'text-muted-foreground'}
                            >
                                {i < currentIndex ? 'Done: ' : i === currentIndex ? 'Now: ' : ''}{s.label}
                            </li>
                        ))}
                    </ol>
                    <div
                        role="progressbar"
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-valuenow={progress}
                        aria-label="Analysis progress"
                        className="h-2 w-full overflow-hidden rounded bg-secondary"
                    >
                        <div className="h-full bg-electric" style={{ width: `${progress}%` }} />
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
    );
}
