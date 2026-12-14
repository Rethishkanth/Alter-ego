import { Suspense, lazy } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { PageSkeleton } from './components/Skeleton';
import { SessionProvider } from './session/SessionProvider';
import { useSession } from './session/useSession';

const LandingPage = lazy(() => import('./pages/LandingPage'));
const ProcessingPage = lazy(() => import('./pages/ProcessingPage'));
const ChatPage = lazy(() => import('./pages/ChatPage'));
const WrappedPage = lazy(() => import('./pages/WrappedPage'));
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'));
// Development-only avatar check page; the condition is false in production builds, so it is left out of them.
const AvatarDevPage = import.meta.env.DEV ? lazy(() => import('./avatar/dev/AvatarDevPage.jsx')) : null;
const RocketboxDevPage = import.meta.env.DEV ? lazy(() => import('./avatar/dev/RocketboxDevPage.jsx')) : null;

function Loading() {
    return <PageSkeleton label="Loading" />;
}

function ReadyGuard({ children }) {
    const { state, loading } = useSession();
    if (loading) return <Loading />;
    if (state === 'ready') return children;
    if (state === 'processing' || state === 'failed') return <Navigate to="/processing" replace />;
    return <Navigate to="/" replace />;
}

function App() {
    return (
        <SessionProvider>
            <Router>
                <Suspense fallback={<Loading />}>
                    <Routes>
                        <Route path="/" element={<LandingPage />} />
                        <Route path="/processing" element={<ProcessingPage />} />
                        <Route path="/chat" element={<ReadyGuard><ChatPage /></ReadyGuard>} />
                        <Route path="/wrapped" element={<ReadyGuard><WrappedPage /></ReadyGuard>} />
                        {AvatarDevPage ? <Route path="/dev/avatar" element={<AvatarDevPage />} /> : null}
                        {RocketboxDevPage ? <Route path="/dev/rocketbox" element={<RocketboxDevPage />} /> : null}
                        <Route path="*" element={<NotFoundPage />} />
                    </Routes>
                </Suspense>
            </Router>
        </SessionProvider>
    );
}

export default App;
