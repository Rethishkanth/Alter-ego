import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createSession, deleteMe, getMe } from '../api/endpoints';
import { clearSessionId, getSessionId, setSessionId } from './store';
import { SessionContext } from './context';

const localTimezone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

async function createAndStore() {
    const created = await createSession(localTimezone());
    setSessionId(created.session_id);
}

export function SessionProvider({ children }) {
    const [me, setMe] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const booting = useRef(null);

    const load = useCallback(async () => {
        try {
            if (!getSessionId()) await createAndStore();
            let data;
            try {
                data = await getMe();
            } catch (err) {
                if (err.code !== 'SESSION_INVALID' && err.status !== 401) throw err;
                await createAndStore();
                data = await getMe();
            }
            setMe(data);
            setError(null);
        } catch (err) {
            setError(err);
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        // Share one in-flight bootstrap so React StrictMode does not create two sessions.
        if (!booting.current) booting.current = load();
    }, [load]);

    const refresh = useCallback(async () => {
        if (!getSessionId()) {
            await load();
            return;
        }
        try {
            setMe(await getMe());
            setError(null);
        } catch (err) {
            setError(err);
        }
    }, [load]);

    const resetData = useCallback(async () => {
        await deleteMe();
        clearSessionId();
        setMe(null);
        setLoading(true);
        await load();
    }, [load]);

    const value = useMemo(() => ({
        sessionId: me?.session_id ?? null,
        state: me?.state ?? 'empty',
        latestJobId: me?.latest_job_id ?? null,
        timezone: me?.timezone ?? null,
        loading,
        error,
        refresh,
        resetData,
    }), [me, loading, error, refresh, resetData]);

    return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
