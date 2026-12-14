import { useState } from 'react';
import AvatarStage from '../AvatarStage.jsx';
import { ACTIVE_AVATAR } from '../avatar.config.js';
import { MOUTH_NAMES } from '../rocketbox/lipsync.js';
import { MOUTH_SHAPES } from '../toon/mouth.js';

// Development-only page for checking the avatar by eye: /dev/avatar?mouth=aa&speak=1&close=1
// ?avatar=rocketbox|toon|twin picks the avatar (default: the active one). Rocketbox mouths: closed, aa, E, I, O, U, PP, FF (or any
// viseme_* name). ?eyes=closed forces a blink. ?panel=phone shows the short, wide phone strip; ?frame=360 lays the page out 360 px wide.
// It is only routed in development builds (see App.jsx).

const SILENT = { analyser: null, playing: false, source: null };
const SPEAKING = { analyser: null, playing: true, source: 'browser' };

export default function AvatarDevPage() {
    const params = new URLSearchParams(window.location.search);
    const avatarId = params.get('avatar') || ACTIVE_AVATAR;
    const shapes = avatarId === 'rocketbox' ? MOUTH_NAMES : MOUTH_SHAPES;
    const initialMouth = params.get('mouth');
    const [mouth, setMouth] = useState(initialMouth && (shapes.includes(initialMouth) || initialMouth.startsWith('viseme_')) ? initialMouth : null);
    const [speaking, setSpeaking] = useState(params.get('speak') === '1');
    const close = params.get('close') === '1';
    if (params.get('grid') === '1') {
        return (
            <main className="grid min-h-screen grid-cols-3 gap-3 bg-background p-3">
                {shapes.map((name) => (
                    <figure key={name} className="flex flex-col gap-1">
                        <figcaption className="text-sm font-medium">{name}</figcaption>
                        <div className="aspect-[4/5] overflow-hidden rounded-lg border border-border bg-muted">
                            <AvatarStage player={SILENT} forcedMouth={name} avatarId={avatarId} />
                        </div>
                    </figure>
                ))}
            </main>
        );
    }
    const label = mouth ? `Mouth: ${mouth}` : speaking ? 'Speaking (simulated)' : 'Idle';

    return (
        // frame=360 lays the page out at exactly 360 px wide, for phone-width screenshots.
        <main className="min-h-screen bg-background p-4" style={params.get('frame') ? { width: `${Number(params.get('frame'))}px` } : undefined}>
            <div className={`mx-auto flex flex-col gap-3 ${close ? 'max-w-none' : 'max-w-md'}`}>
                <h1 className="text-lg font-medium" data-testid="avatar-dev-label">{label}</h1>
                {/* panel=phone mimics the stacked chat layout on phones: a short, wide strip. */}
                <div className={`overflow-hidden rounded-xl border border-border bg-muted ${params.get('panel') === 'phone' ? 'h-[26dvh] min-h-[168px]' : 'aspect-[4/5]'}`}>
                    <AvatarStage player={speaking ? SPEAKING : SILENT} forcedMouth={mouth ?? ''} avatarId={avatarId} />
                </div>
                <div className="flex flex-wrap gap-2">
                    {shapes.map((name) => (
                        <button
                            key={name}
                            type="button"
                            onClick={() => setMouth(name)}
                            className={`min-h-9 rounded-md border px-3 text-sm ${mouth === name ? 'border-foreground' : 'border-input'}`}
                        >
                            {name}
                        </button>
                    ))}
                    <button type="button" onClick={() => setMouth(null)} className="min-h-9 rounded-md border border-input px-3 text-sm">
                        auto
                    </button>
                    <button type="button" onClick={() => setSpeaking((v) => !v)} className="min-h-9 rounded-md border border-input px-3 text-sm">
                        {speaking ? 'stop speech' : 'simulate speech'}
                    </button>
                </div>
            </div>
        </main>
    );
}
