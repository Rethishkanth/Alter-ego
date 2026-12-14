import { useEffect, useState } from 'react';

/**
 * Check whether the avatar file exists.
 * @param {string | null} url  null means there is no file to check (procedural avatar)
 * @returns {'loading' | 'present' | 'missing' | 'none'}
 */
export function useAvatarFile(url) {
    const [state, setState] = useState(url ? 'loading' : 'none');
    useEffect(() => {
        if (!url) {
            setState('none');
            return undefined;
        }
        let cancelled = false;
        setState('loading');
        fetch(url, { method: 'HEAD' })
            .then((res) => {
                if (cancelled) return;
                // Vite's dev server answers unknown paths with index.html (200), so check the type too.
                const type = res.headers && res.headers.get ? res.headers.get('content-type') || '' : '';
                setState(res.ok && !type.includes('text/html') ? 'present' : 'missing');
            })
            .catch(() => {
                if (!cancelled) setState('missing');
            });
        return () => {
            cancelled = true;
        };
    }, [url]);
    return state;
}
