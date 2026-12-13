import { lazy, Suspense, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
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

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background';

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

    const showSuggestions = !loading && messages.length === 0;
    const caption = profile?.persona?.catchphrase;

    return (
        <div className="flex h-[100dvh] flex-col md:flex-row">
            <a
                href="#chat-panel"
                className={`sr-only rounded-md bg-primary px-3 py-2 font-semibold text-primary-foreground focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-20 ${FOCUS}`}
            >
                Skip to chat
            </a>
            <aside className="h-[40dvh] shrink-0 p-3 md:h-auto md:w-5/12 md:p-4">
                {lowPower ? (
                    <AvatarPoster
                        caption="3D avatar is off to save battery on this device."
                        action={(
                            <button
                                type="button"
                                onClick={() => setLowPower(false)}
                                className={`rounded-md border border-electric px-3 py-1 text-sm ${FOCUS}`}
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
            </aside>
            <section
                id="chat-panel"
                tabIndex={-1}
                className="flex min-h-0 flex-1 flex-col border-t border-border focus:outline-none md:w-7/12 md:border-l md:border-t-0"
            >
                <header className="flex items-center justify-between gap-2 border-b border-border p-3">
                    <h1 className="text-sm font-semibold tracking-wide">Chat with your twin</h1>
                    <Link to="/wrapped" className={`rounded text-sm text-electric underline ${FOCUS}`}>See my Wrapped</Link>
                    <div className="relative">
                        <button
                            type="button"
                            aria-label="Menu"
                            aria-expanded={menuOpen}
                            onClick={() => setMenuOpen((v) => !v)}
                            className={`rounded px-2 py-1 hover:bg-accent ${FOCUS}`}
                        >
                            ...
                        </button>
                        {menuOpen ? (
                            <div className="absolute right-0 z-10 mt-1 rounded border border-border bg-secondary p-1">
                                <button
                                    type="button"
                                    onClick={onDelete}
                                    className={`whitespace-nowrap rounded px-3 py-1 text-sm hover:bg-accent ${FOCUS}`}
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
                        <div className="max-w-[85%] rounded-lg border border-border bg-secondary px-4 py-3 text-sm">
                            <p>Hey, it is your twin. I know what you watch, so ask me anything about it.</p>
                        </div>
                    )}
                />
                {showSuggestions ? (
                    <SuggestedQuestions
                        questions={pickQuestions(profile?.suggested_questions)}
                        onPick={(q) => sendText(q)}
                        disabled={sending}
                    />
                ) : null}
                <label className="flex items-center gap-2 px-4 pt-2 text-xs">
                    <input
                        type="checkbox"
                        checked={speakReplies}
                        className={FOCUS}
                        onChange={(e) => {
                            setSpeakReplies(e.target.checked);
                            if (!e.target.checked) player.stop();
                        }}
                    />
                    Speak replies
                </label>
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
                    <div role="alert" className="flex items-center gap-3 border-t border-primary px-4 py-2 text-sm">
                        <span>{error.message}</span>
                        {error.retryable ? (
                            <button type="button" onClick={retry} className={`rounded underline ${FOCUS}`}>Retry</button>
                        ) : null}
                    </div>
                ) : null}
                {deleteError ? <p role="alert" className="px-4 py-2 text-sm">{deleteError.message}</p> : null}
            </section>
        </div>
    );
}
