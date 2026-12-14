/** Flat stand-in for the 3D twin. It carries the avatar's own colour, the one bright element on any screen it appears. */
export function AvatarBust({ className = 'h-28 w-24 sm:h-40 sm:w-32' }) {
    return (
        <svg viewBox="0 0 120 140" className={`text-avatar ${className}`} role="img" aria-label="Avatar illustration">
            <path d="M14 140 Q14 94 60 94 Q106 94 106 140 Z" fill="currentColor" />
            <rect x="51" y="76" width="18" height="22" fill="currentColor" />
            <circle cx="60" cy="50" r="31" fill="currentColor" />
            <circle cx="49" cy="48" r="4" fill="hsl(var(--background))" />
            <circle cx="71" cy="48" r="4" fill="hsl(var(--background))" />
            <path d="M48 62 Q60 72 72 62" stroke="hsl(var(--background))" strokeWidth="3.5" fill="none" strokeLinecap="round" />
        </svg>
    );
}

export default function AvatarPoster({ caption = 'Add your avatar at frontend/public/avatars/twin.vrm', action = null }) {
    return (
        <div className="flex h-full min-h-[160px] flex-col items-center justify-center gap-3 p-6 text-center">
            <AvatarBust />
            <p className="max-w-xs text-sm text-muted-foreground">{caption}</p>
            {action}
        </div>
    );
}
