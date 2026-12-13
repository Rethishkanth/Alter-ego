import { useEffect, useState } from 'react';
import { getProfile } from '../api/endpoints';

/**
 * Load the profile once.
 * @returns {{profile: object | null, error: Error | null}}
 */
export function useProfile() {
    const [profile, setProfile] = useState(null);
    const [error, setError] = useState(null);

    useEffect(() => {
        let cancelled = false;
        getProfile()
            .then((data) => { if (!cancelled) setProfile(data); })
            .catch((err) => { if (!cancelled) setError(err); });
        return () => { cancelled = true; };
    }, []);

    return { profile, error };
}
