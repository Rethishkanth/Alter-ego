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
            className="sticky bottom-0 flex items-end gap-2 border-t border-border bg-background p-3"
            onSubmit={(e) => { e.preventDefault(); submit(); }}
        >
            {leading}
            <textarea
                id="chat-message"
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={onKeyDown}
                rows={1}
                maxLength={500}
                aria-label="Message"
                placeholder="Ask about your watch history..."
                className="max-h-32 flex-1 resize-none rounded-md border border-input bg-transparent px-3 py-2 text-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
            />
            <button
                type="submit"
                aria-label="Send message"
                disabled={disabled || !text.trim()}
                className="rounded-md bg-primary p-2 text-primary-foreground disabled:opacity-40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
            >
                <Send size={16} aria-hidden="true" />
            </button>
        </form>
    );
}
