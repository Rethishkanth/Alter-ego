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
                        <Route path="*" element={<NotFoundPage />} />
                    </Routes>
                </Suspense>
            </Router>
        </SessionProvider>
    );
}

export default App;
