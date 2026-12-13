import { useCallback, useEffect, useRef, useState } from 'react';

const MIME_CANDIDATES = [
    ['audio/webm;codecs=opus', 'webm'],
    ['audio/ogg;codecs=opus', 'ogg'],
    ['audio/mp4', 'm4a'],
];
const MIN_RECORDING_MS = 600;
const TIMESLICE_MS = 250;
const TICK_MS = 100;

/** First supported recording MIME type, in our preference order. */
export function pickMime() {
    if (typeof MediaRecorder === 'undefined') return null;
    for (const [mime] of MIME_CANDIDATES) {
        if (MediaRecorder.isTypeSupported(mime)) return mime;
    }
    return null;
}

/** File extension that matches a MIME type. */
export function extensionFor(mime) {
    const base = String(mime || '').toLowerCase();
    if (base.includes('ogg')) return 'ogg';
    if (base.includes('mp4')) return 'm4a';
    return 'webm';
}

/**
 * Microphone recorder with limits and cleanup.
 * @param {{maxSeconds?: number, onRecorded?: (blob: Blob, filename: string) => (void | Promise<void>)}} [options]
 * @returns {{state: 'idle'|'requesting'|'recording'|'transcribing', level: number, secondsLeft: number,
 *   error: string | null, start: () => Promise<void>, stop: () => void}}
 */
export function useMicRecorder({ maxSeconds = 30, onRecorded } = {}) {
    const [state, setState] = useState('idle');
    const [level, setLevel] = useState(0);
    const [secondsLeft, setSecondsLeft] = useState(maxSeconds);
    const [error, setError] = useState(null);

    const onRecordedRef = useRef(onRecorded);
    const maxRef = useRef(maxSeconds);
    const active = useRef(null); // {stream, recorder, ctx, timer, startedAt, chunks, mime}
    const alive = useRef(true);

    useEffect(() => {
        onRecordedRef.current = onRecorded;
        maxRef.current = maxSeconds;
    });

    const release = useCallback(() => {
        const a = active.current;
        active.current = null;
        if (!a) return;
        clearInterval(a.timer);
        if (a.recorder) {
            a.recorder.ondataavailable = null;
            a.recorder.onstop = null;
            a.recorder.onerror = null;
            try {
                if (a.recorder.state !== 'inactive') a.recorder.stop();
            } catch {
                // already stopped
            }
        }
        a.stream.getTracks().forEach((track) => track.stop());
        if (a.ctx) a.ctx.close().catch(() => {});
    }, []);

    useEffect(() => {
        alive.current = true;
        return () => {
            alive.current = false;
            release();
        };
    }, [release]);

    const finish = useCallback(async (a, chunks, mime) => {
        const elapsed = Date.now() - a.startedAt;
        release();
        if (!alive.current) return;
        if (elapsed < MIN_RECORDING_MS) {
            setState('idle');
            setLevel(0);
            return;
        }
        const blob = new Blob(chunks, { type: mime });
        const filename = `recording.${extensionFor(mime)}`;
        setLevel(0);
        setState('transcribing');
        try {
            await onRecordedRef.current?.(blob, filename);
        } finally {
            if (alive.current) setState('idle');
        }
    }, [release]);

    const stop = useCallback(() => {
        const a = active.current;
        if (a?.recorder && a.recorder.state !== 'inactive') a.recorder.stop();
    }, []);

    const start = useCallback(async () => {
        release(); // double start: drop any previous stream first
        setError(null);
        setState('requesting');
        let stream;
        try {
            stream = await navigator.mediaDevices.getUserMedia({
                audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
            });
        } catch (err) {
            if (!alive.current) return;
            setState('idle');
            setError(err && err.name === 'NotAllowedError'
                ? 'Microphone access was denied.'
                : 'Could not open the microphone.');
            return;
        }
        if (!alive.current) {
            stream.getTracks().forEach((track) => track.stop());
            return;
        }
        release();

        const mime = pickMime();
        let recorder;
        try {
            recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
        } catch {
            stream.getTracks().forEach((track) => track.stop());
            setState('idle');
            setError('Recording is not supported in this browser.');
            return;
        }
        const usedMime = mime || recorder.mimeType || 'audio/webm';
        const chunks = [];
        const a = { stream, recorder, ctx: null, analyser: null, timer: null, startedAt: Date.now() };
        active.current = a;

        try {
            const Ctx = window.AudioContext || window.webkitAudioContext;
            if (Ctx) {
                a.ctx = new Ctx();
                a.analyser = a.ctx.createAnalyser();
                a.analyser.fftSize = 512;
                a.ctx.createMediaStreamSource(stream).connect(a.analyser);
            }
        } catch {
            a.ctx = null;
            a.analyser = null;
        }

        recorder.ondataavailable = (event) => {
            if (event.data && event.data.size > 0) chunks.push(event.data);
        };
        recorder.onstop = () => { finish(a, chunks, usedMime); };
        recorder.onerror = () => {
            release();
            if (!alive.current) return;
            setState('idle');
            setLevel(0);
            setError('Recording failed. Try again.');
        };

        const samples = new Uint8Array(a.analyser ? a.analyser.fftSize : 0);
        a.timer = setInterval(() => {
            const elapsedS = (Date.now() - a.startedAt) / 1000;
            setSecondsLeft(Math.max(0, Math.ceil(maxRef.current - elapsedS)));
            if (a.analyser) {
                a.analyser.getByteTimeDomainData(samples);
                let sum = 0;
                for (const v of samples) sum += ((v - 128) / 128) ** 2;
                setLevel(Math.min(1, Math.sqrt(sum / samples.length) * 3));
            }
            if (elapsedS >= maxRef.current && recorder.state !== 'inactive') recorder.stop();
        }, TICK_MS);

        setSecondsLeft(maxRef.current);
        recorder.start(TIMESLICE_MS);
        setState('recording');
    }, [finish, release]);

    return { state, level, secondsLeft, error, start, stop };
}
