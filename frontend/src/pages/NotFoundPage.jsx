import { Link } from 'react-router-dom';

export default function NotFoundPage() {
    return (
        <main className="flex min-h-[100dvh] flex-col items-center justify-center gap-4 p-6 text-center">
            <h1 className="text-2xl font-semibold tracking-wide">This page wandered off</h1>
            <Link
                to="/"
                className="rounded-md underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
            >
                Back to the start
            </Link>
        </main>
    );
}
