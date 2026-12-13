import { useEffect, useState } from 'react';
import { getConfig } from '../api/endpoints';

let cached = null;

/**
 * Backend config (voice availability, limits). Fetched once per page load; null until loaded or if unreachable.
 * @returns {{config: object | null}}
 */
export function useConfig() {
    const [config, setConfig] = useState(cached);

    useEffect(() => {
        if (cached) return undefined;
        let cancelled = false;
        getConfig()
            .then((data) => {
                cached = data;
                if (!cancelled) setConfig(data);
            })
            .catch(() => {});
        return () => { cancelled = true; };
    }, []);

    return { config };
}
