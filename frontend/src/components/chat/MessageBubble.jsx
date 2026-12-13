import { Volume2 } from 'lucide-react';
import CitationsDrawer from './CitationsDrawer';
import FeedbackButtons from './FeedbackButtons';
import GroundingChip from './GroundingChip';

export default function MessageBubble({ message, player = null }) {
    const isUser = message.role === 'user';
    const citations = message.citations ?? [];
    return (
        <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
            <div
                className={`max-w-[85%] rounded-lg px-4 py-3 text-sm ${isUser ? 'bg-primary text-primary-foreground' : 'border border-border bg-secondary text-foreground'}`}
            >
                <p className="whitespace-pre-wrap break-words">{message.text}</p>
                {!isUser ? (
                    <div className="mt-2 space-y-1">
                        {player && !String(message.id).startsWith('local-') ? (
                            <div className="flex items-center gap-2">
                                <button
                                    type="button"
                                    aria-label="Play reply"
                                    onClick={() => player.play(message.id, message.text)}
                                    className="rounded p-1 hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                                >
                                    <Volume2 size={14} aria-hidden="true" />
                                </button>
                                {player.source === 'browser' && player.messageId === message.id ? (
                                    <span className="rounded border border-border px-1 text-xs">basic voice</span>
                                ) : null}
                            </div>
                        ) : null}
                        <GroundingChip grounding={message.grounding} count={citations.length} />
                        <CitationsDrawer citations={citations} />
                        {!String(message.id).startsWith('local-') ? <FeedbackButtons messageId={message.id} /> : null}
                    </div>
                ) : null}
            </div>
        </div>
    );
}
