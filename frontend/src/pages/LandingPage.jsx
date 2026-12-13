import { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { Link, useNavigate } from 'react-router-dom';
import { Upload } from 'lucide-react';
import { uploadFile } from '../api/endpoints';
import { useSession } from '../session/useSession';

const MAX_BYTES = 50 * 1024 * 1024;

function plural(n, word) {
    return `${n} ${word}${n === 1 ? '' : 's'}`;
}

function describeStats(stats) {
    const kept = `Kept ${plural(stats.kept_events, 'watch')} of ${plural(stats.unique_videos, 'video')}.`;
    const d = stats.dropped ?? {};
    const parts = [];
    if (d.not_a_watch) parts.push(plural(d.not_a_watch, 'search'));
    if (d.ad) parts.push(plural(d.ad, 'ad'));
    if (d.duplicate) parts.push(plural(d.duplicate, 'duplicate'));
    if (d.no_time) parts.push(`${plural(d.no_time, 'entry')} without a time`);
    if (d.empty_title) parts.push(`${plural(d.empty_title, 'entry')} without a title`);
    return parts.length ? `${kept} Skipped ${parts.join(', ')}.` : kept;
}

function UnsupportedFormat() {
    return (
        <div className="space-y-2 text-left">
            <p>That file has no watch history we can read. In Google Takeout:</p>
            <ol className="list-decimal pl-5">
                <li>Open takeout.google.com and deselect everything.</li>
                <li>Select only YouTube and YouTube Music, then choose History.</li>
                <li>Under format choose JSON for YouTube history, not HTML.</li>
                <li>Export, download the zip and drop it here.</li>
            </ol>
        </div>
    );
}

function errorBody(err) {
    switch (err.code) {
        case 'UNSUPPORTED_FORMAT': return <UnsupportedFormat />;
        case 'EMPTY_HISTORY': return <p>We found no watched videos in that file. Is it the right export?</p>;
        case 'TOO_LARGE': return <p>That file is larger than 50 MB. Export only the YouTube watch history.</p>;
        case 'INVALID_UPLOAD': return <p>That file could not be read as a zip or JSON file.</p>;
        case 'JOB_RUNNING':
            return <p>An analysis is already running. <Link to="/processing" className="underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background">See its progress</Link>.</p>;
        case 'NETWORK':
        case 'TIMEOUT':
            return <p>Is the backend running on 127.0.0.1:8000?</p>;
        default: return <p>{err.message}</p>;
    }
}

export default function LandingPage() {
    const navigate = useNavigate();
    const { refresh, error: sessionError } = useSession();
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const [summary, setSummary] = useState(null);

    const onDrop = useCallback(async (accepted, rejected) => {
        setError(null);
        setSummary(null);
        if (rejected.length > 0) {
            const code = rejected[0].errors.some((e) => e.code === 'file-too-large') ? 'TOO_LARGE' : 'UNSUPPORTED_FORMAT';
            setError({ code, message: 'That file cannot be used.' });
            return;
        }
        if (accepted.length === 0) return;
        setBusy(true);
        try {
            const res = await uploadFile(accepted[0]);
            setSummary(describeStats(res.stats));
            await refresh();
            navigate('/processing');
        } catch (err) {
            setError(err);
        } finally {
            setBusy(false);
        }
    }, [navigate, refresh]);

    const { getRootProps, getInputProps, isDragActive } = useDropzone({
        onDrop,
        accept: { 'application/zip': ['.zip'], 'application/json': ['.json'] },
        maxSize: MAX_BYTES,
        multiple: false,
        disabled: busy,
    });

    return (
        <main className="mx-auto flex min-h-[100dvh] max-w-2xl flex-col items-center justify-center gap-6 p-6 text-center sm:p-8">
            <h1 className="text-3xl font-bold tracking-wide sm:text-4xl">
                Meet your <span className="text-primary">YouTube twin</span>
            </h1>
            <p className="text-muted-foreground">
                Drop your Google Takeout watch history and chat with a twin who knows exactly what you binge.
            </p>
            <div
                {...getRootProps({
                    tabIndex: 0,
                    role: 'button',
                    'aria-label': 'Upload your Takeout zip or watch-history JSON file',
                    className: `w-full cursor-pointer rounded-lg border-2 border-dashed p-8 shadow-glow-cyan sm:p-10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background ${isDragActive ? 'border-electric bg-accent' : 'border-border'}`,
                })}
            >
                <input {...getInputProps()} />
                <Upload className="mx-auto mb-3 text-electric" aria-hidden="true" />
                <p>{busy ? 'Uploading and reading your history...' : isDragActive ? 'Drop it here' : 'Drag a .zip or .json file here, or press Enter to choose'}</p>
            </div>
            {summary ? <p role="status">{summary}</p> : null}
            {error ? (
                <div role="alert" className="w-full rounded-lg border border-primary bg-secondary p-4 text-sm">
                    {errorBody(error)}
                </div>
            ) : null}
            {sessionError && !error ? (
                <p role="alert" className="text-sm">Is the backend running on 127.0.0.1:8000?</p>
            ) : null}
            <details className="w-full rounded-lg border border-border bg-secondary p-4 text-left text-sm">
                <summary className="cursor-pointer rounded font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background">How to get your Takeout</summary>
                <ol className="mt-3 list-decimal space-y-1 pl-5 text-muted-foreground">
                    <li>Go to Google Takeout (takeout.google.com) and deselect everything.</li>
                    <li>Select only &quot;YouTube and YouTube Music&quot;.</li>
                    <li>Under the history option, choose <strong className="text-foreground">JSON</strong> as the format.</li>
                    <li>Export, download the zip and drop it here.</li>
                </ol>
            </details>
            <p className="text-xs text-muted-foreground">
                Runs on your computer. Nothing is uploaded to the internet.
            </p>
        </main>
    );
}
