import { useEffect, useState } from 'react';
import { getJob } from '../api/endpoints';

const FAST_MS = 1500;
const SLOW_MS = 5000;
const BACKOFF_AFTER_MS = 60000;

/**
 * Poll one job until it is ready or failed.
 * @param {string | null | undefined} jobId
 * @returns {{job: object | null, error: Error | null, restart: () => void}}
 */
export function useJob(jobId) {
    const [job, setJob] = useState(null);
    const [error, setError] = useState(null);
    const [round, setRound] = useState(0);

    useEffect(() => {
        if (!jobId) return undefined;
        let cancelled = false;
        let timer = null;
        const startedAt = Date.now();
        setJob(null);
        setError(null);

        const clear = () => {
            if (timer !== null) {
                clearTimeout(timer);
                timer = null;
            }
        };

        const schedule = () => {
            clear();
            if (cancelled || document.hidden) return;
            const delay = Date.now() - startedAt >= BACKOFF_AFTER_MS ? SLOW_MS : FAST_MS;
            timer = setTimeout(tick, delay);
        };

        async function tick() {
            timer = null;
            if (cancelled) return;
            try {
                const next = await getJob(jobId);
                if (cancelled) return;
                setJob(next);
                setError(null);
                if (next.status === 'ready' || next.status === 'failed') return;
            } catch (err) {
                if (cancelled) return;
                setError(err);
            }
            schedule();
        }

        const onVisibility = () => {
            if (document.hidden) clear();
            else if (!cancelled && timer === null) tick();
        };

        document.addEventListener('visibilitychange', onVisibility);
        tick();
        return () => {
            cancelled = true;
            clear();
            document.removeEventListener('visibilitychange', onVisibility);
        };
    }, [jobId, round]);

    return { job, error, restart: () => setRound((n) => n + 1) };
}
