import { getSessionId } from '../session/store';

export const API_BASE_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';

/** Error raised for every failed API call (envelope, network or timeout). */
export class AppError extends Error {
    /**
     * @param {{code: string, message: string, retryable?: boolean, status?: number, requestId?: string | null}} info
     */
    constructor({ code, message, retryable = false, status = 0, requestId = null }) {
        super(message);
        this.name = 'AppError';
        this.code = code;
        this.retryable = retryable;
        this.status = status;
        this.requestId = requestId;
    }
}

/**
 * Fetch with session header, timeout, abort and error-envelope parsing. Returns the Response (ok or 204).
 * @param {string} method
 * @param {string} path
 * @param {{json?: unknown, form?: FormData, signal?: AbortSignal, timeoutMs?: number}} [options]
 * @returns {Promise<Response>}
 */
async function call(method, path, { json, form, signal, timeoutMs = 15000 } = {}) {
    const headers = {};
    const sessionId = getSessionId();
    if (sessionId) headers['X-Session-Id'] = sessionId;
    let body;
    if (form !== undefined) {
        body = form;
    } else if (json !== undefined) {
        headers['Content-Type'] = 'application/json';
        body = JSON.stringify(json);
    }

    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
        timedOut = true;
        controller.abort();
    }, timeoutMs);
    if (signal) {
        if (signal.aborted) controller.abort();
        else signal.addEventListener('abort', () => controller.abort(), { once: true });
    }

    let response;
    try {
        response = await fetch(`${API_BASE_URL}${path}`, { method, headers, body, signal: controller.signal });
    } catch (err) {
        if (timedOut) {
            throw new AppError({ code: 'TIMEOUT', message: 'The request took too long.', retryable: true });
        }
        if (err && err.name === 'AbortError') {
            throw new AppError({ code: 'ABORTED', message: 'The request was cancelled.', retryable: false });
        }
        throw new AppError({ code: 'NETWORK', message: 'Could not reach the backend.', retryable: true });
    } finally {
        clearTimeout(timer);
    }

    if (!response.ok) {
        let data = null;
        try {
            data = await response.json();
        } catch {
            data = null;
        }
        const env = data && data.error ? data.error : null;
        throw new AppError({
            code: env?.code ?? `HTTP_${response.status}`,
            message: env?.message ?? 'Request could not be processed.',
            retryable: env?.retryable ?? false,
            status: response.status,
            requestId: env?.request_id ?? null,
        });
    }
    return response;
}

/**
 * Call the backend and return the parsed JSON body (null for 204).
 * @param {string} method
 * @param {string} path
 * @param {{json?: unknown, form?: FormData, signal?: AbortSignal, timeoutMs?: number}} [options]
 * @returns {Promise<any>}
 */
export async function request(method, path, options = {}) {
    const response = await call(method, path, options);
    if (response.status === 204) return null;
    try {
        return await response.json();
    } catch {
        return null;
    }
}

/**
 * Same as request() but returns the raw response body (for audio).
 * @param {string} method
 * @param {string} path
 * @param {{json?: unknown, form?: FormData, signal?: AbortSignal, timeoutMs?: number}} [options]
 * @returns {Promise<ArrayBuffer>}
 */
export async function requestBinary(method, path, options = {}) {
    const response = await call(method, path, { timeoutMs: 60000, ...options });
    return response.arrayBuffer();
}
