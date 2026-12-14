import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

const send = vi.fn(() => Promise.resolve({ id: 'm9', text: 'ok' }));
const stop = vi.fn();
const chat = {
    messages: [
        { id: 'u1', role: 'user', text: 'What is my top channel?' },
        { id: 'a1', role: 'assistant', text: 'Alpha.', grounding: 'exact', citations: [] },
    ],
    sending: false, loading: false, error: null,
};

vi.mock('../avatar/AvatarStage.jsx', () => ({ default: () => <div data-testid="avatar-stage" /> }));
vi.mock('../hooks/useChat', () => ({ useChat: () => ({ ...chat, send, retry: vi.fn() }) }));
vi.mock('../hooks/useProfile', () => ({
    useProfile: () => ({ profile: { suggested_questions: ['What is my top channel?', 'When do I watch?'] } }),
}));
vi.mock('../hooks/useConfig', () => ({ useConfig: () => ({ config: { tts: { available: false }, stt: { available: false } } }) }));
vi.mock('../hooks/useAudioPlayer', () => ({
    useAudioPlayer: () => ({ play: vi.fn(), stop, analyser: null, playing: false, source: null, messageId: null }),
}));
vi.mock('../session/useSession', () => ({ useSession: () => ({ resetData: vi.fn() }) }));

import ChatPage from './ChatPage';

function renderPage() {
    return render(<MemoryRouter><ChatPage /></MemoryRouter>);
}

describe('ChatPage after the first message', () => {
    it('keeps suggested questions available, without the one already asked', () => {
        renderPage();
        const group = screen.getByRole('group', { name: 'Suggested questions' });
        expect(group).toBeTruthy();
        expect(screen.queryByRole('button', { name: 'What is my top channel?' })).toBeNull();
        fireEvent.click(screen.getByRole('button', { name: 'When do I watch?' }));
        expect(send).toHaveBeenCalledWith('When do I watch?');
    });

    it('speak replies is a labelled switch near the header and starts off', () => {
        renderPage();
        const toggle = screen.getByRole('switch', { name: 'Speak replies' });
        expect(toggle.checked).toBe(false);
        fireEvent.click(toggle);
        expect(toggle.checked).toBe(true);
        fireEvent.click(toggle);
        expect(stop).toHaveBeenCalled();
    });
});
