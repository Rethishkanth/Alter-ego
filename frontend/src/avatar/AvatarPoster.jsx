export default function AvatarPoster({ caption = 'Add your avatar at frontend/public/avatars/twin.vrm', action = null }) {
    return (
        <div className="flex h-full min-h-[160px] flex-col items-center justify-center gap-3 rounded-lg border border-border bg-secondary p-6 text-center">
            <svg viewBox="0 0 120 140" className="h-28 w-24 text-primary sm:h-40 sm:w-32" role="img" aria-label="Avatar illustration">
                <circle cx="60" cy="48" r="30" fill="currentColor" opacity="0.25" />
                <circle cx="50" cy="44" r="4" fill="currentColor" />
                <circle cx="70" cy="44" r="4" fill="currentColor" />
                <path d="M48 58 Q60 68 72 58" stroke="currentColor" strokeWidth="3" fill="none" strokeLinecap="round" />
                <path d="M20 135 Q20 90 60 90 Q100 90 100 135 Z" fill="currentColor" opacity="0.25" />
            </svg>
            <p className="max-w-xs text-sm text-muted-foreground">{caption}</p>
            {action}
        </div>
    );
}
