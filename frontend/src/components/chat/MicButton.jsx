import { useState } from 'react';
import { Loader2, Mic, Square } from 'lucide-react';
import { transcribeAudio } from '../../api/endpoints';
import { useConfig } from '../../hooks/useConfig';
import { useMicRecorder } from '../../hooks/useMicRecorder';

const MESSAGES = {
    NO_SPEECH: "Didn't catch that, try again or type",
    STT_UNAVAILABLE: 'Voice input is off; type instead',
};

export default function MicButton({ onTranscript, onStart, disabled }) {
    const { config } = useConfig();
    const [sttError, setSttError] = useState(null);
    const maxSeconds = config?.max_audio_s ?? 30;

    const { state, level, secondsLeft, error, start, stop } = useMicRecorder({
        maxSeconds,
        onRecorded: async (blob, filename) => {
            try {
                const result = await transcribeAudio(blob, filename);
                onTranscript(result.text);
            } catch (err) {
                setSttError(MESSAGES[err.code] ?? 'Voice input failed; type instead');
            }
        },
    });

    if (!config?.stt?.available) return null;

    const recording = state === 'recording';
    const busy = state === 'requesting' || state === 'transcribing';

    function toggle() {
        if (recording) {
            stop();
            return;
        }
        setSttError(null);
        onStart?.();
        start();
    }

    const message = sttError ?? error;
    return (
        <div className="flex items-center gap-2">
            <button
                type="button"
                aria-label={recording ? 'Stop recording' : 'Record a question'}
                aria-pressed={recording}
                disabled={busy || (disabled && !recording)}
                onClick={toggle}
                className={`inline-flex h-11 w-11 items-center justify-center rounded-lg text-muted-foreground transition-colors disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background ${recording ? 'bg-signal text-signal-foreground' : 'hover:bg-accent hover:text-foreground'}`}
            >
                {busy ? <Loader2 size={18} strokeWidth={1.5} className="animate-spin" aria-hidden="true" /> : recording ? <Square size={18} strokeWidth={1.5} aria-hidden="true" /> : <Mic size={18} strokeWidth={1.5} aria-hidden="true" />}
            </button>
            {recording ? (
                <>
                    <div className="h-2 w-16 overflow-hidden rounded-sm bg-muted" aria-hidden="true">
                        <div className="h-full bg-signal" style={{ width: `${Math.round(level * 100)}%` }} />
                    </div>
                    <span className="text-xs tabular-nums" aria-label="Seconds left">{secondsLeft}s</span>
                </>
            ) : null}
            {state === 'transcribing' ? <span className="text-xs">Transcribing...</span> : null}
            {message ? <span role="alert" className="text-xs">{message}</span> : null}
        </div>
    );
}
