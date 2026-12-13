import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useMicRecorder } from './useMicRecorder';

let tracks;
let recorders;

class FakeRecorder {
    static supported = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'];
    static isTypeSupported(mime) {
        return FakeRecorder.supported.includes(mime);
    }
    constructor(stream, options = {}) {
        this.stream = stream;
        this.mimeType = options.mimeType ?? '';
        this.state = 'inactive';
        recorders.push(this);
    }
    start() {
        this.state = 'recording';
    }
    stop() {
        if (this.state === 'inactive') return;
        this.state = 'inactive';
        this.ondataavailable?.({ data: new Blob(['abc'], { type: this.mimeType }) });
        this.onstop?.();
    }
}

async function advance(ms) {
    await act(async () => {
        await vi.advanceTimersByTimeAsync(ms);
    });
}

describe('useMicRecorder', () => {
    beforeEach(() => {
        vi.useFakeTimers();
        tracks = [{ stop: vi.fn() }];
        recorders = [];
        FakeRecorder.supported = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'];
        vi.stubGlobal('MediaRecorder', FakeRecorder);
        vi.stubGlobal('AudioContext', undefined);
        Object.defineProperty(navigator, 'mediaDevices', {
            configurable: true,
            value: { getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => tracks }) },
        });
    });
    afterEach(() => {
        vi.useRealTimers();
        vi.unstubAllGlobals();
    });

    it('stops all tracks on unmount', async () => {
        const { result, unmount } = renderHook(() => useMicRecorder({ onRecorded: vi.fn() }));
        await act(async () => { await result.current.start(); });
        expect(result.current.state).toBe('recording');
        unmount();
        expect(tracks[0].stop).toHaveBeenCalled();
    });

    it('extension follows mime', async () => {
        const onRecorded = vi.fn();
        const { result } = renderHook(() => useMicRecorder({ onRecorded }));
        await act(async () => { await result.current.start(); });
        await advance(1000);
        await act(async () => { result.current.stop(); });
        expect(onRecorded).toHaveBeenCalledTimes(1);
        expect(onRecorded.mock.calls[0][1]).toBe('recording.webm');

        FakeRecorder.supported = ['audio/mp4'];
        tracks = [{ stop: vi.fn() }];
        await act(async () => { await result.current.start(); });
        await advance(1000);
        await act(async () => { result.current.stop(); });
        expect(onRecorded.mock.calls[1][1]).toBe('recording.m4a');
        expect(tracks[0].stop).toHaveBeenCalled();
    });

    it('ignores recordings under 0.6s', async () => {
        const onRecorded = vi.fn();
        const { result } = renderHook(() => useMicRecorder({ onRecorded }));
        await act(async () => { await result.current.start(); });
        await advance(300);
        await act(async () => { result.current.stop(); });
        expect(onRecorded).not.toHaveBeenCalled();
        expect(result.current.state).toBe('idle');
        expect(tracks[0].stop).toHaveBeenCalled();
    });

    it('auto-stops at max seconds', async () => {
        const onRecorded = vi.fn();
        const { result } = renderHook(() => useMicRecorder({ maxSeconds: 3, onRecorded }));
        await act(async () => { await result.current.start(); });
        await advance(1000);
        expect(result.current.secondsLeft).toBe(2);
        await advance(2200);
        expect(onRecorded).toHaveBeenCalledTimes(1);
        expect(result.current.state).toBe('idle');
        expect(tracks[0].stop).toHaveBeenCalled();
    });
});
