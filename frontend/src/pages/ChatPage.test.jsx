import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

vi.mock('../avatar/AvatarStage.jsx', () => ({ default: () => <div data-testid="avatar-stage" /> }));
vi.mock('../hooks/useChat', () => ({
    useChat: () => ({ messages: [], sending: false, loading: false, error: null, send: vi.fn(), retry: vi.fn() }),
}));
vi.mock('../hooks/useProfile', () => ({ useProfile: () => ({ profile: { suggested_questions: ['What is my top channel?'] } }) }));
vi.mock('../hooks/useConfig', () => ({ useConfig: () => ({ config: { tts: { available: false }, stt: { available: false } } }) }));
vi.mock('../hooks/useAudioPlayer', () => ({
    useAudioPlayer: () => ({ play: vi.fn(), stop: vi.fn(), analyser: null, playing: false, source: null, messageId: null }),
}));
vi.mock('../session/useSession', () => ({ useSession: () => ({ resetData: vi.fn() }) }));

import ChatPage from './ChatPage';

describe('ChatPage', () => {
    it('empty chat shows suggested questions', () => {
        render(<MemoryRouter><ChatPage /></MemoryRouter>);
        expect(screen.getByText(/it is your twin/i)).toBeTruthy();
        expect(screen.getByRole('button', { name: 'What is my top channel?' })).toBeTruthy();
        const chips = screen.getAllByRole('button').filter((b) => b.className.includes('rounded-full'));
        expect(chips).toHaveLength(5);
        expect(screen.getByRole('link', { name: 'Skip to chat' })).toBeTruthy();
    });
});
