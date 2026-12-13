/** One grey block that pulses while content loads. */
export function Skeleton({ className = '' }) {
    return <div aria-hidden="true" className={`skeleton ${className}`} />;
}

/** Full-page loading placeholder with a polite status label for screen readers. */
export function PageSkeleton({ label = 'Loading' }) {
    return (
        <main
            role="status"
            aria-label={label}
            className="mx-auto flex min-h-[100dvh] w-full max-w-xl flex-col items-center justify-center gap-4 p-6"
        >
            <Skeleton className="h-8 w-2/3" />
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-4 w-1/2" />
        </main>
    );
}
