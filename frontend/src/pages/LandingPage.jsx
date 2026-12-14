import { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { Link, useNavigate } from 'react-router-dom';
import { Upload } from 'lucide-react';
import { uploadFile } from '../api/endpoints';
import Carousel3D from '../components/ui/Carousel3D';
import { FOCUS } from '../components/ui/focus';
import SkipLink from '../components/ui/SkipLink';
import { AvatarCard, ExampleCard, PrivacyCard, TakeoutCard, WrappedCard } from '../components/landing/LandingCards';
import { useSession } from '../session/useSession';

const MAX_BYTES = 50 * 1024 * 1024;

const LANDING_CARDS = [
    { id: 'example', label: 'Example question', node: <ExampleCard /> },
    { id: 'wrapped', label: 'Wrapped preview', node: <WrappedCard /> },
    { id: 'avatar', label: 'Your twin', node: <AvatarCard /> },
    { id: 'takeout', label: 'How to get your Takeout', node: <TakeoutCard /> },
    { id: 'privacy', label: 'Privacy', node: <PrivacyCard /> },
];
const LANDING_START = 2; // the avatar card, the one bright element, starts in front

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
            return <p>An analysis is already running. <Link to="/processing" className={`underline ${FOCUS}`}>See its progress</Link>.</p>;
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
        <div className="min-h-[100dvh] overflow-x-clip">
            <SkipLink href="#upload">Skip to upload</SkipLink>
            <main className="mx-auto flex w-full max-w-[1600px] flex-col px-6 pb-16 pt-5 sm:px-8 lg:px-12">
                <header className="flex min-h-11 items-center justify-between border-b border-foreground pb-3">
                    <p className="text-base font-medium">Alter-ego</p>
                    <p className="text-sm text-muted-foreground">Local, private</p>
                </header>

                <h1 className="display mt-6 text-[25vw] md:mt-8 md:text-[12.4vw] 2xl:text-[12rem]">
                    <span className="block md:inline">Your</span>{' '}
                    <span className="block md:inline">YouTube</span>{' '}
                    <span className="block md:inline">twin</span>
                </h1>

                <div className="mt-6 grid items-center gap-6 md:mt-8 md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] md:gap-10">
                    <p className="max-w-md text-lg leading-relaxed text-muted-foreground">
                        Drop your Google Takeout watch history and chat with a twin who knows exactly what you binge.
                    </p>
                    <div
                        {...getRootProps({
                            id: 'upload',
                            tabIndex: 0,
                            role: 'button',
                            'aria-label': 'Upload your Takeout zip or watch-history JSON file',
                            className: `flex w-full cursor-pointer flex-col items-stretch gap-4 rounded-xl border-2 border-dashed border-foreground p-5 transition-colors sm:flex-row sm:items-center sm:justify-between ${FOCUS} ${isDragActive ? 'bg-foreground text-background' : 'bg-card hover:bg-secondary'}`,
                        })}
                    >
                        <input {...getInputProps()} />
                        <span className="flex min-w-0 items-center gap-3">
                            <Upload className="shrink-0" size={24} strokeWidth={1.5} aria-hidden="true" />
                            <span className="text-base leading-snug">{busy ? 'Uploading and reading your history...' : isDragActive ? 'Drop it here' : 'Drag a .zip or .json file here, or press Enter to choose'}</span>
                        </span>
                        <span aria-hidden="true" className="inline-flex min-h-11 shrink-0 items-center justify-center rounded-lg bg-primary px-6 text-sm font-medium text-primary-foreground">
                            Choose file
                        </span>
                    </div>
                </div>

                {summary ? <p role="status" className="mt-4">{summary}</p> : null}
                {error ? (
                    <div role="alert" className="mt-4 w-full rounded-lg border border-destructive bg-card p-4 text-sm">
                        {errorBody(error)}
                    </div>
                ) : null}
                {sessionError && !error ? (
                    <p role="alert" className="mt-4 text-sm">Is the backend running on 127.0.0.1:8000?</p>
                ) : null}
            </main>

            <div className="mx-auto mt-4 w-full max-w-[1800px]">
                <Carousel3D cards={LANDING_CARDS} label="What your twin can do" initialIndex={LANDING_START} />
            </div>

            <footer className="mx-auto mt-10 grid w-full max-w-[1600px] gap-8 border-t border-border px-6 pb-16 pt-6 sm:px-8 md:grid-cols-2 lg:px-12">
                <p className="max-w-md text-sm leading-relaxed text-muted-foreground">
                    <span className="font-medium text-foreground">Ask in plain words.</span>{' '}
                    Answers come from your own history, with the videos behind them one click away.
                </p>
                <p className="max-w-md text-sm leading-relaxed text-muted-foreground">
                    <span className="font-medium text-foreground">See your Wrapped.</span>{' '}
                    Nine slides about how you watch, and a scorecard image you can save.
                </p>
            </footer>
        </div>
    );
}
