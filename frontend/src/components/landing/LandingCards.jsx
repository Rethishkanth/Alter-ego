import { Lock } from 'lucide-react';
import { AvatarBust } from '../../avatar/AvatarPoster';
import Credit from '../ui/Credit';

const SHELL = 'flex h-full flex-col justify-between gap-3 overflow-hidden rounded-xl border p-5 shadow-[0_8px_24px_rgba(0,0,0,0.10)]';

function Caption({ children, dark = false }) {
    return <p className={`text-xs leading-4 ${dark ? 'text-neutral-400' : 'text-muted-foreground'}`}>{children}</p>;
}

/** Example question and answer, the same conversation the old landing page showed. */
export function ExampleCard() {
    return (
        <figure aria-label="Example conversation" className={`${SHELL} m-0 border-border bg-card`}>
            <div className="space-y-3">
                <Caption>Example question</Caption>
                <p className="ml-auto w-fit max-w-[90%] rounded-lg rounded-br-sm bg-primary px-3 py-2 text-sm text-primary-foreground">
                    When do I usually watch?
                </p>
                <p className="w-fit max-w-[96%] rounded-lg rounded-bl-sm border border-border bg-secondary px-3 py-2 text-sm leading-relaxed">
                    You watch most around 7 am, and 32% of your watching happens late at night.
                </p>
            </div>
            <Credit />
        </figure>
    );
}

/** A Wrapped slide in miniature: a giant figure on a grey step. */
export function WrappedCard() {
    return (
        <div className={`${SHELL} border-neutral-400 bg-neutral-300 text-foreground`}>
            <div className="space-y-2">
                <p className="border-t border-foreground pt-2 text-xs leading-4">Late-night share</p>
                <p className="display text-[8rem] tabular-nums leading-[0.85]">32%</p>
                <p className="text-sm leading-snug">of your watching happens late at night.</p>
            </div>
            <Credit className="!text-neutral-800" />
        </div>
    );
}

/** The twin, in the avatar's own colour. */
export function AvatarCard() {
    return (
        <div className={`${SHELL} border-border bg-muted`}>
            <div className="flex min-h-0 flex-1 items-end justify-center">
                <AvatarBust className="h-44 w-auto" />
            </div>
            <div className="space-y-2">
                <p className="text-sm leading-snug">Your twin answers in text, or out loud when you switch on Speak replies.</p>
                <Credit className="!text-neutral-700" />
            </div>
        </div>
    );
}

/** Black poster card, like the one in the reference: condensed white type and a small credit. */
export function TakeoutCard() {
    return (
        <div className={`${SHELL} border-neutral-800 bg-neutral-950 text-neutral-100`}>
            <div className="space-y-3">
                <h2 className="display text-4xl text-white">How to get your Takeout</h2>
                <ol className="list-decimal space-y-2 pl-4 text-[13px] leading-snug text-neutral-300 marker:tabular-nums">
                    <li>Open takeout.google.com and deselect everything.</li>
                    <li>Select only &quot;YouTube and YouTube Music&quot;.</li>
                    <li>Under history, choose <strong className="font-medium text-white">JSON</strong> as the format.</li>
                    <li>Export, download the zip and drop it here.</li>
                </ol>
            </div>
            <Credit tone="dark" />
        </div>
    );
}

export function PrivacyCard() {
    return (
        <div className={`${SHELL} border-border bg-card`}>
            <div className="space-y-4">
                <Lock size={20} strokeWidth={1.5} className="text-foreground" aria-hidden="true" />
                <h2 className="display text-5xl">Local only</h2>
                <p className="text-base leading-snug">Runs on your computer. Nothing is uploaded to the internet.</p>
                <p className="text-sm leading-snug text-muted-foreground">Delete everything any time from the chat menu.</p>
            </div>
            <Credit />
        </div>
    );
}

