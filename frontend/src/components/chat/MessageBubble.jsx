import { Volume2 } from 'lucide-react';
import CitationsDrawer from './CitationsDrawer';
import FeedbackButtons from './FeedbackButtons';
import GroundingChip from './GroundingChip';

export default function MessageBubble({ message, player = null }) {
    const isUser = message.role === 'user';
    const citations = message.citations ?? [];
    const saved = !String(message.id).startsWith('local-');
    return (
        <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
            <div
                className={`max-w-[92%] rounded-lg px-4 py-3 text-[15px] leading-relaxed sm:max-w-[80%] ${isUser
                    ? 'rounded-br-sm bg-primary text-primary-foreground'
                    : 'rounded-bl-sm border border-border bg-card text-foreground'}`}
            >
                <p className="whitespace-pre-wrap break-words">{message.text}</p>
                {!isUser ? (
                    <div className="mt-3 flex flex-wrap items-center gap-x-3 border-t border-border pt-2">
                        {player && saved ? (
                            <div className="flex items-center gap-2">
                                <button
                                    type="button"
                                    aria-label="Play reply"
                                    onClick={() => player.play(message.id, message.text)}
                                    className="-my-2 inline-flex h-11 w-11 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                                >
                                    <Volume2 size={16} strokeWidth={1.5} aria-hidden="true" />
                                </button>
                                {player.source === 'browser' && player.messageId === message.id ? (
                                    <span className="rounded border border-border px-1 text-xs text-muted-foreground">basic voice</span>
                                ) : null}
                            </div>
                        ) : null}
                        <GroundingChip grounding={message.grounding} count={citations.length} />
                        <CitationsDrawer citations={citations} />
                        {saved ? <div className="ml-auto"><FeedbackButtons messageId={message.id} /></div> : null}
                    </div>
                ) : null}
            </div>
        </div>
    );
}
