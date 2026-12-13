import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppError, request } from './client';

function jsonResponse(status, body) {
    return new Response(body === null ? null : JSON.stringify(body), { status });
}

describe('api client', () => {
    beforeEach(() => {
        window.localStorage.clear();
    });
    afterEach(() => {
        vi.unstubAllGlobals();
        vi.useRealTimers();
    });

    it('parses error envelope into AppError', async () => {
        vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(422, {
            error: { code: 'EMPTY_HISTORY', message: 'Nothing here.', retryable: false, request_id: 'r1' },
        })));
        const err = await request('POST', '/v1/uploads').catch((e) => e);
        expect(err).toBeInstanceOf(AppError);
        expect(err.code).toBe('EMPTY_HISTORY');
        expect(err.message).toBe('Nothing here.');
        expect(err.status).toBe(422);
        expect(err.requestId).toBe('r1');
    });

    it('adds X-Session-Id header', async () => {
        window.localStorage.setItem('alterego.session', 'abc-123');
        const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }));
        vi.stubGlobal('fetch', fetchMock);
        await request('GET', '/v1/sessions/me');
        expect(fetchMock.mock.calls[0][1].headers['X-Session-Id']).toBe('abc-123');
    });

    it('timeout becomes TIMEOUT', async () => {
        vi.useFakeTimers();
        vi.stubGlobal('fetch', vi.fn((url, init) => new Promise((resolve, reject) => {
            init.signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
        })));
        const pending = request('GET', '/v1/jobs/x', { timeoutMs: 1000 }).catch((e) => e);
        await vi.advanceTimersByTimeAsync(1001);
        const err = await pending;
        expect(err.code).toBe('TIMEOUT');
        expect(err.retryable).toBe(true);
    });

    it('204 returns null', async () => {
        vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
        await expect(request('DELETE', '/v1/sessions/me')).resolves.toBeNull();
    });
});
