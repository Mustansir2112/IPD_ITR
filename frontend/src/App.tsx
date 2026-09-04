import { Toaster } from "react-hot-toast";
import { Navigate, Route, BrowserRouter as Router, Routes } from "react-router-dom";

import { ErrorBoundary } from "./components/layout/ErrorBoundary";
import { LandingPage } from "./pages/LandingPage";
import { ProcessingPage } from "./pages/ProcessingPage";
import { ResultsPage } from "./pages/ResultsPage";

export default function App() {
  return (
    <ErrorBoundary>
      <Router>
        <Toaster
          position="top-right"
          toastOptions={{
            style: { fontSize: "0.875rem", maxWidth: "28rem" },
            duration: 6000,
          }}
        />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          {/* The session id lives in the URL so a refresh, a shared link or a
              browser restart can pick the session back up from the server
              rather than dropping the user back at the upload screen. */}
          <Route path="/processing/:sessionId" element={<ProcessingPage />} />
          <Route path="/results/:sessionId" element={<ResultsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Router>
    </ErrorBoundary>
  );
}
