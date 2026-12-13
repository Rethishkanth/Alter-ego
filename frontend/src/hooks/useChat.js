import { useCallback, useEffect, useRef, useState } from 'react';
import { getMessages, sendChat } from '../api/endpoints';

/**
 * Chat state: history, optimistic send, one request at a time.
 * @returns {{messages: object[], sending: boolean, error: Error | null, send: (text: string) => Promise<object | null>,
 *   retry: () => Promise<void>, loading: boolean}}
 */
export function useChat() {
    const [messages, setMessages] = useState([]);
    const [sending, setSending] = useState(false);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const inFlight = useRef(false);
    const lastText = useRef(null);

    const loadHistory = useCallback(async (isCancelled = () => false) => {
        setLoading(true);
        setError(null);
        try {
            const data = await getMessages();
            if (!isCancelled()) setMessages(data.messages);
        } catch (err) {
            if (!isCancelled()) setError(err);
        } finally {
            if (!isCancelled()) setLoading(false);
        }
    }, []);

    useEffect(() => {
        let cancelled = false;
        loadHistory(() => cancelled);
        return () => { cancelled = true; };
    }, [loadHistory]);

    const send = useCallback(async (text) => {
        const trimmed = text.trim();
        if (!trimmed || inFlight.current) return null;
        inFlight.current = true;
        lastText.current = trimmed;
        const clientMsgId = crypto.randomUUID();
        setSending(true);
        setError(null);
        setMessages((prev) => [...prev, { id: `local-${clientMsgId}`, role: 'user', text: trimmed }]);
        try {
            const reply = await sendChat(trimmed, clientMsgId);
            const assistant = {
                id: reply.message_id,
                role: 'assistant',
                text: reply.answer,
                intent: reply.intent,
                grounding: reply.grounding,
                citations: reply.citations ?? [],
                ttsAvailable: reply.tts_available,
            };
            setMessages((prev) => [...prev, assistant]);
            lastText.current = null;
            return assistant;
        } catch (err) {
            setError(err);
            setMessages((prev) => prev.filter((m) => m.id !== `local-${clientMsgId}`));
            return null;
        } finally {
            inFlight.current = false;
            setSending(false);
        }
    }, []);

    const retry = useCallback(async () => {
        if (lastText.current) return send(lastText.current);
        await loadHistory();
        return null;
    }, [send, loadHistory]);

    return { messages, sending, loading, error, send, retry };
}
