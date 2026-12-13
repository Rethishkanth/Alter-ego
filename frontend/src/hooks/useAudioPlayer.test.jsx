import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../api/client', () => ({ requestBinary: vi.fn() }));

import { requestBinary } from '../api/client';
import { useAudioPlayer } from './useAudioPlayer';

let speak;
let cancel;
let sourceNode;

class FakeAudioContext {
    constructor() {
        this.state = 'running';
        this.destination = {};
    }
    createAnalyser() {
        return { fftSize: 0, connect: vi.fn() };
    }
    createBufferSource() {
        sourceNode = { connect: vi.fn(), disconnect: vi.fn(), start: vi.fn(), stop: vi.fn(), buffer: null };
        return sourceNode;
    }
    decodeAudioData() {
        return Promise.resolve({ duration: 1 });
    }
    resume() {
        return Promise.resolve();
    }
    close() {
        return Promise.resolve();
    }
}

function ttsError() {
    return Object.assign(new Error('off'), { code: 'TTS_UNAVAILABLE' });
}

describe('useAudioPlayer', () => {
    beforeEach(() => {
        speak = vi.fn();
        cancel = vi.fn();
        sourceNode = null;
        requestBinary.mockReset();
        vi.stubGlobal('AudioContext', FakeAudioContext);
        vi.stubGlobal('SpeechSynthesisUtterance', class { constructor(text) { this.text = text; } });
        Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: { speak, cancel } });
    });

    it('falls back to speechSynthesis on TTS_UNAVAILABLE', async () => {
        requestBinary.mockRejectedValue(ttsError());
        const { result } = renderHook(() => useAudioPlayer());
        await act(async () => { await result.current.play('m1', 'hello there'); });
        expect(speak).toHaveBeenCalledTimes(1);
        expect(speak.mock.calls[0][0].text).toBe('hello there');
        expect(result.current.source).toBe('browser');
    });

    it('never speaks empty text', async () => {
        requestBinary.mockRejectedValue(ttsError());
        const { result } = renderHook(() => useAudioPlayer());
        await act(async () => { await result.current.play('m1', ''); });
        await act(async () => { await result.current.play('m2', undefined); });
        await act(async () => { await result.current.play('m3', '   '); });
        expect(speak).not.toHaveBeenCalled();
        expect(result.current.playing).toBe(false);
    });

    it('stop cancels speech and source', async () => {
        requestBinary.mockResolvedValue(new ArrayBuffer(8));
        const { result } = renderHook(() => useAudioPlayer());
        await act(async () => { await result.current.play('m1', 'hello'); });
        expect(result.current.source).toBe('server');
        expect(sourceNode.start).toHaveBeenCalled();
        expect(result.current.playing).toBe(true);
        act(() => { result.current.stop(); });
        expect(sourceNode.stop).toHaveBeenCalled();
        expect(cancel).toHaveBeenCalled();
        expect(result.current.playing).toBe(false);
    });
});
