import { useCallback, useEffect, useRef, useState } from 'react';
import { requestBinary } from '../api/client';

/**
 * Plays assistant replies: server TTS through an AnalyserNode, browser speechSynthesis as the last fallback.
 * @param {{ttsAvailable?: boolean}} [options]
 * @returns {{play: (messageId: string, text: string) => Promise<void>, stop: () => void,
 *   analyser: AnalyserNode | null, playing: boolean, messageId: string | null,
 *   source: 'server' | 'browser' | null, error: Error | null}}
 */
export function useAudioPlayer({ ttsAvailable = true } = {}) {
    const [playing, setPlaying] = useState(false);
    const [messageId, setMessageId] = useState(null);
    const [source, setSource] = useState(null);
    const [analyser, setAnalyser] = useState(null);
    const [error, setError] = useState(null);

    const ctxRef = useRef(null);
    const analyserRef = useRef(null);
    const sourceNodeRef = useRef(null);
    const abortRef = useRef(null);
    const generation = useRef(0);
    const availableRef = useRef(ttsAvailable);

    useEffect(() => {
        availableRef.current = ttsAvailable;
    });

    const ensureContext = useCallback(() => {
        if (!ctxRef.current) {
            const Ctx = window.AudioContext || window.webkitAudioContext;
            if (!Ctx) return null;
            const ctx = new Ctx();
            const node = ctx.createAnalyser();
            node.fftSize = 1024;
            node.connect(ctx.destination);
            ctxRef.current = ctx;
            analyserRef.current = node;
            setAnalyser(node);
        }
        if (ctxRef.current.state === 'suspended') ctxRef.current.resume().catch(() => {});
        return ctxRef.current;
    }, []);

    const halt = useCallback(() => {
        generation.current += 1;
        if (abortRef.current) {
            abortRef.current.abort();
            abortRef.current = null;
        }
        const node = sourceNodeRef.current;
        sourceNodeRef.current = null;
        if (node) {
            node.onended = null;
            try {
                node.stop();
            } catch {
                // not started or already stopped
            }
            node.disconnect();
        }
        if (typeof window !== 'undefined' && window.speechSynthesis) window.speechSynthesis.cancel();
    }, []);

    const stop = useCallback(() => {
        halt();
        setPlaying(false);
    }, [halt]);

    const speakInBrowser = useCallback((id, text, gen) => {
        const synth = typeof window !== 'undefined' ? window.speechSynthesis : undefined;
        if (!synth || typeof text !== 'string' || !text.trim()) {
            setPlaying(false);
            return;
        }
        const utterance = new window.SpeechSynthesisUtterance(text);
        const done = () => {
            if (generation.current === gen) setPlaying(false);
        };
        utterance.onend = done;
        utterance.onerror = done;
        setSource('browser');
        setMessageId(id);
        setPlaying(true);
        synth.speak(utterance);
    }, []);

    const play = useCallback(async (id, text) => {
        halt();
        const gen = generation.current;
        setError(null);
        if (!availableRef.current) {
            speakInBrowser(id, text, gen);
            return;
        }
        const ctx = ensureContext();
        if (!ctx) {
            speakInBrowser(id, text, gen);
            return;
        }
        const controller = new AbortController();
        abortRef.current = controller;
        setMessageId(id);
        setSource('server');
        setPlaying(true);
        try {
            const bytes = await requestBinary('GET', `/v1/tts/${encodeURIComponent(id)}`, { signal: controller.signal });
            if (generation.current !== gen) return;
            const buffer = await ctx.decodeAudioData(bytes);
            if (generation.current !== gen) return;
            const node = ctx.createBufferSource();
            node.buffer = buffer;
            node.connect(analyserRef.current);
            node.onended = () => {
                if (generation.current === gen) {
                    sourceNodeRef.current = null;
                    setPlaying(false);
                }
            };
            sourceNodeRef.current = node;
            node.start();
        } catch (err) {
            if (generation.current !== gen) return;
            if (err && err.code === 'ABORTED') return;
            if (err && err.code === 'TTS_UNAVAILABLE') {
                speakInBrowser(id, text, gen);
                return;
            }
            setPlaying(false);
            setError(err);
        }
    }, [ensureContext, halt, speakInBrowser]);

    useEffect(() => () => {
        halt();
        if (ctxRef.current) {
            ctxRef.current.close().catch(() => {});
            ctxRef.current = null;
        }
    }, [halt]);

    return { play, stop, analyser, playing, messageId, source, error };
}
