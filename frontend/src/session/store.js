const KEY = 'alterego.session';

/**
 * Read the stored session id.
 * @returns {string | null}
 */
export function getSessionId() {
    try {
        return window.localStorage.getItem(KEY);
    } catch {
        return null;
    }
}

/**
 * Store the session id.
 * @param {string} id
 * @returns {void}
 */
export function setSessionId(id) {
    try {
        window.localStorage.setItem(KEY, id);
    } catch {
        // storage unavailable (private mode): the session lives only until reload
    }
}

/**
 * Forget the stored session id.
 * @returns {void}
 */
export function clearSessionId() {
    try {
        window.localStorage.removeItem(KEY);
    } catch {
        // nothing to clear
    }
}
