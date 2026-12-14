import { renderHook, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { useAvatarFile } from './useAvatarFile.js';

afterEach(() => {
    vi.unstubAllGlobals();
});

describe('useAvatarFile', () => {
    it('missing file returns missing', async () => {
        vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 404 }));
        const { result } = renderHook(() => useAvatarFile('/avatars/twin.vrm'));
        expect(result.current).toBe('loading');
        await waitFor(() => expect(result.current).toBe('missing'));
    });

    it('present file returns present', async () => {
        vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200, headers: new Headers({ 'content-type': 'model/gltf-binary' }) }));
        const { result } = renderHook(() => useAvatarFile('/avatars/twin.vrm'));
        await waitFor(() => expect(result.current).toBe('present'));
    });

    it('no url (procedural avatar) skips the check', () => {
        const fetchMock = vi.fn();
        vi.stubGlobal('fetch', fetchMock);
        const { result } = renderHook(() => useAvatarFile(null));
        expect(result.current).toBe('none');
        expect(fetchMock).not.toHaveBeenCalled();
    });
});
