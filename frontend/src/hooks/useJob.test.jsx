import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../api/endpoints', () => ({ getJob: vi.fn() }));

import { getJob } from '../api/endpoints';
import { useJob } from './useJob';

const running = { job_id: 'j', status: 'running', stage: 'tagging', progress: 0.1, message: 'x', error: null };

async function advance(ms) {
    await act(async () => {
        await vi.advanceTimersByTimeAsync(ms);
    });
}

describe('useJob', () => {
    beforeEach(() => {
        vi.useFakeTimers();
        getJob.mockReset();
        getJob.mockResolvedValue(running);
    });
    afterEach(() => {
        vi.useRealTimers();
    });

    it('polls every 1.5s', async () => {
        renderHook(() => useJob('j'));
        await advance(0);
        expect(getJob).toHaveBeenCalledTimes(1);
        await advance(1500);
        expect(getJob).toHaveBeenCalledTimes(2);
        await advance(1500);
        expect(getJob).toHaveBeenCalledTimes(3);
    });

    it('stops on ready', async () => {
        getJob.mockResolvedValueOnce(running).mockResolvedValue({ ...running, status: 'ready' });
        const { result } = renderHook(() => useJob('j'));
        await advance(0);
        await advance(1500);
        expect(result.current.job.status).toBe('ready');
        const calls = getJob.mock.calls.length;
        await advance(20000);
        expect(getJob).toHaveBeenCalledTimes(calls);
    });

    it('backs off to 5s after 60s', async () => {
        renderHook(() => useJob('j'));
        await advance(61000);
        const before = getJob.mock.calls.length;
        await advance(5000);
        expect(getJob.mock.calls.length - before).toBe(1);
    });

    it('clears timers on unmount', async () => {
        const { unmount } = renderHook(() => useJob('j'));
        await advance(0);
        unmount();
        const calls = getJob.mock.calls.length;
        await advance(20000);
        expect(getJob).toHaveBeenCalledTimes(calls);
        expect(vi.getTimerCount()).toBe(0);
    });
});
