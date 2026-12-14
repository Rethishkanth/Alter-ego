import { useState } from 'react';
import { Send } from 'lucide-react';

export default function Composer({ onSend, disabled, leading = null }) {
    const [text, setText] = useState('');

    function submit() {
        if (disabled || !text.trim()) return;
        onSend(text);
        setText('');
    }

    function onKeyDown(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            submit();
        }
    }

    return (
        <form
            className="flex items-end gap-2 px-4 pb-4 pt-2"
            onSubmit={(e) => { e.preventDefault(); submit(); }}
        >
            <div className="flex min-w-0 flex-1 items-end gap-1 rounded-lg border border-input bg-card px-2 focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2 focus-within:ring-offset-background">
                {leading}
                <textarea
                    id="chat-message"
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    onKeyDown={onKeyDown}
                    rows={1}
                    maxLength={500}
                    aria-label="Message"
                    placeholder="Ask your twin anything..."
                    className="max-h-32 min-h-11 min-w-0 flex-1 resize-none bg-transparent px-2 py-3 text-[15px] leading-5 placeholder:text-muted-foreground focus:outline-none"
                />
            </div>
            <button
                type="submit"
                aria-label="Send message"
                disabled={disabled || !text.trim()}
                className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground transition-colors hover:bg-neutral-800 disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
            >
                <Send size={18} strokeWidth={1.5} aria-hidden="true" />
            </button>
        </form>
    );
}
