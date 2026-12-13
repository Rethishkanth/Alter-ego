import { useContext } from 'react';
import { SessionContext } from './context';

/**
 * Read the session context.
 * @returns {{sessionId: string|null, state: string, latestJobId: string|null, timezone: string|null,
 *   loading: boolean, error: Error|null, refresh: () => Promise<void>, resetData: () => Promise<void>}}
 */
export function useSession() {
    const value = useContext(SessionContext);
    if (!value) throw new Error('useSession must be used inside SessionProvider');
    return value;
}
