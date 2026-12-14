import { lazy, Suspense, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { MoreHorizontal } from 'lucide-react';
import { FOCUS } from '../components/ui/focus';
import AvatarPoster from '../avatar/AvatarPoster';
import Composer from '../components/chat/Composer';
import MicButton from '../components/chat/MicButton';
import MessageList from '../components/chat/MessageList';
import SuggestedQuestions from '../components/chat/SuggestedQuestions';
import { useAudioPlayer } from '../hooks/useAudioPlayer';
import { useChat } from '../hooks/useChat';
import { useConfig } from '../hooks/useConfig';
import { useProfile } from '../hooks/useProfile';
import { useSession } from '../session/useSession';

const AvatarStage = lazy(() => import('../avatar/AvatarStage.jsx'));

const DEFAULT_QUESTIONS = [
    'What do I watch the most?',
    'What have I rewatched the most?',
    'When do I usually watch?',
    'Which channel do I watch the most?',
    'What is my vibe in one sentence?',
];

/** Low-power mode: a small screen on a device with 4 or fewer logical cores starts with the poster, not the 3D canvas. */
function startsInLowPowerMode() {
    return typeof navigator !== 'undefined'
        && navigator.hardwareConcurrency <= 4
        && typeof window !== 'undefined'
        && window.innerWidth < 768;
}

/** Exactly five suggestions: the profile's own first, padded with defaults. */
function pickQuestions(fromProfile) {
    const own = Array.isArray(fromProfile) ? fromProfile.filter((q) => typeof q === 'string' && q.trim()) : [];
    const merged = [...own];
    for (const q of DEFAULT_QUESTIONS) {
        if (merged.length >= 5) break;
        if (!merged.includes(q)) merged.push(q);
    }
    return merged.slice(0, 5);
}

export default function ChatPage() {
    const navigate = useNavigate();
    const { resetData } = useSession();
    const { profile } = useProfile();
    const { messages, sending, loading, error, send, retry } = useChat();
    const { config } = useConfig();
    const player = useAudioPlayer({ ttsAvailable: config?.tts?.available ?? true });
    const [speakReplies, setSpeakReplies] = useState(false);
    const [menuOpen, setMenuOpen] = useState(false);
    const [deleteError, setDeleteError] = useState(null);
    const [lowPower, setLowPower] = useState(startsInLowPowerMode);

    async function onDelete() {
        setMenuOpen(false);
        if (!window.confirm('Delete all your data from this computer? This cannot be undone.')) return;
        try {
            await resetData();
            navigate('/', { replace: true });
        } catch (err) {
            setDeleteError(err);
        }
    }

    async function sendText(text, fromMic = false) {
        player.stop();
        const reply = await send(text);
        if (reply && (fromMic || speakReplies)) player.play(reply.id, reply.text);
    }

    const asked = new Set(messages.filter((m) => m.role === 'user').map((m) => m.text.trim().toLowerCase()));
    const questions = pickQuestions(profile?.suggested_questions)
        .filter((q) => messages.length === 0 || !asked.has(q.toLowerCase()));
    const caption = profile?.persona?.catchphrase;

    return (
        <div className="flex h-[100dvh] flex-col lg:flex-row">
            <a
                href="#chat-panel"
                className="skip-link"
            >
                Skip to chat
            </a>
            <aside className="h-[26dvh] min-h-[168px] shrink-0 p-3 lg:h-auto lg:w-[36%] lg:max-w-md lg:self-center lg:p-4 lg:pr-0">
                <div className="flex h-full flex-col overflow-hidden rounded-xl border border-border bg-muted lg:h-auto">
                    <div className="min-h-0 flex-1 lg:aspect-[4/5] lg:flex-none">
                        {lowPower ? (
                            <AvatarPoster
                                caption="3D avatar is off to save battery on this device."
                                action={(
                                    <button
                                        type="button"
                                        onClick={() => setLowPower(false)}
                                        className={`min-h-11 rounded-lg border border-input px-4 text-sm ${FOCUS}`}
                                    >
                                        Show 3D avatar
                                    </button>
                                )}
                            />
                        ) : (
                            <Suspense fallback={<AvatarPoster caption="Loading avatar..." />}>
                                <AvatarStage
                                    caption={caption}
                                    player={{ analyser: player.analyser, playing: player.playing, source: player.source }}
                                />
                            </Suspense>
                        )}
                    </div>
                    {caption ? (
                        <p className="hidden border-t border-border bg-card px-4 py-3 text-center text-sm text-muted-foreground lg:block">
                            {caption}
                        </p>
                    ) : null}
                </div>
            </aside>
            <section
                id="chat-panel"
                tabIndex={-1}
                className="flex min-h-0 min-w-0 flex-1 flex-col focus:outline-none"
            >
                <header className="flex flex-wrap items-center gap-x-2 border-b border-foreground px-4 py-1 sm:py-3">
                    <h1 className="display mr-auto whitespace-nowrap text-3xl lg:text-4xl max-sm:sr-only">Chat with your twin</h1>
                    <label className="flex min-h-11 cursor-pointer items-center gap-2 whitespace-nowrap text-sm text-muted-foreground max-sm:mr-auto">
                        <input
                            type="checkbox"
                            role="switch"
                            checked={speakReplies}
                            className="peer sr-only"
                            onChange={(e) => {
                                setSpeakReplies(e.target.checked);
                                if (!e.target.checked) player.stop();
                            }}
                        />
                        <span
                            aria-hidden="true"
                            className="relative h-6 w-10 shrink-0 rounded-full border border-input bg-card transition-colors peer-checked:border-primary peer-checked:bg-primary peer-focus-visible:ring-2 peer-focus-visible:ring-ring peer-focus-visible:ring-offset-2 peer-focus-visible:ring-offset-background [&>span]:peer-checked:translate-x-4 [&>span]:peer-checked:bg-primary-foreground"
                        >
                            <span className="absolute left-0.5 top-0.5 h-4 w-4 rounded-full bg-muted-foreground transition-transform duration-200" />
                        </span>
                        <span className="peer-checked:text-foreground">Speak replies</span>
                    </label>
                    <Link
                        to="/wrapped"
                        className={`inline-flex min-h-11 items-center whitespace-nowrap rounded-lg border border-input px-3 text-sm font-medium sm:px-4 transition-colors hover:bg-accent ${FOCUS}`}
                    >
                        See my Wrapped
                    </Link>
                    <div className="relative">
                        <button
                            type="button"
                            aria-label="Menu"
                            aria-expanded={menuOpen}
                            onClick={() => setMenuOpen((v) => !v)}
                            className={`inline-flex h-11 w-11 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground ${FOCUS}`}
                        >
                            <MoreHorizontal size={18} strokeWidth={1.5} aria-hidden="true" />
                        </button>
                        {menuOpen ? (
                            <div className="absolute right-0 z-10 mt-1 rounded-lg border border-border bg-popover p-1 shadow-[0_8px_24px_rgba(0,0,0,0.10)]">
                                <button
                                    type="button"
                                    onClick={onDelete}
                                    className={`min-h-11 whitespace-nowrap rounded-md px-4 text-left text-sm hover:bg-accent ${FOCUS}`}
                                >
                                    Delete my data
                                </button>
                            </div>
                        ) : null}
                    </div>
                </header>
                <MessageList
                    messages={messages}
                    sending={sending}
                    loading={loading}
                    player={player}
                    emptyState={(
                        <div className="max-w-[92%] rounded-lg rounded-bl-sm border border-border bg-card px-4 py-3 text-[15px] leading-relaxed sm:max-w-[80%]">
                            <p>Hey, it is your twin. I know what you watch, so ask me anything about it.</p>
                        </div>
                    )}
                />
                <div className="mx-auto w-full max-w-3xl">
                    {!loading ? (
                        <SuggestedQuestions
                            questions={questions}
                            onPick={(q) => sendText(q)}
                            disabled={sending}
                            compact={messages.length > 0}
                        />
                    ) : null}
                    <Composer
                        onSend={(text) => sendText(text)}
                        disabled={sending}
                        leading={(
                            <MicButton
                                disabled={sending}
                                onStart={player.stop}
                                onTranscript={(text) => sendText(text, true)}
                            />
                        )}
                    />
                    {error ? (
                        <div role="alert" className="mx-4 mb-3 flex items-center gap-3 rounded-lg border border-destructive px-4 py-2 text-sm">
                            <span>{error.message}</span>
                            {error.retryable ? (
                                <button type="button" onClick={retry} className={`min-h-11 rounded px-1 underline ${FOCUS}`}>Retry</button>
                            ) : null}
                        </div>
                    ) : null}
                    {deleteError ? <p role="alert" className="px-4 pb-3 text-sm">{deleteError.message}</p> : null}
                </div>
            </section>
        </div>
    );
}
