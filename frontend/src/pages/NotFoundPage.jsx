import { Link } from 'react-router-dom';
import SkipLink from '../components/ui/SkipLink';
import { FOCUS } from '../components/ui/focus';

export default function NotFoundPage() {
    return (
        <>
            <SkipLink />
            <main id="main" className="mx-auto flex min-h-[100dvh] w-full max-w-[1600px] flex-col justify-center gap-6 overflow-x-clip px-6 py-10 sm:px-8 lg:px-12">
                <p className="border-b border-foreground pb-3 text-sm text-muted-foreground">Error 404</p>
                <h1 className="display text-[29vw] md:text-[19vw] 2xl:text-[19rem]">
                    <span className="block md:inline">Not</span>{' '}
                    <span className="block md:inline">found</span>
                </h1>
                <p className="max-w-md text-lg leading-relaxed text-muted-foreground">This page wandered off. Nothing here but this sentence.</p>
                <Link
                    to="/"
                    className={`inline-flex min-h-11 w-fit items-center rounded-lg bg-primary px-6 text-sm font-medium text-primary-foreground transition-colors hover:bg-neutral-800 ${FOCUS}`}
                >
                    Back to the start
                </Link>
            </main>
        </>
    );
}
