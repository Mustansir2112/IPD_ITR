import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";

interface State {
  error: Error | null;
}

/** Without this, any render error blanks the whole page and the user is left
 *  looking at white space mid-filing with no way back. */
export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Unhandled error in ITR Agent:", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;

    return (
      <div className="flex min-h-screen items-center justify-center bg-ink-50 px-6">
        <div className="max-w-md rounded-lg border border-payable-border bg-white p-6 text-center shadow-sm">
          <h1 className="text-lg font-semibold text-ink-900">Something went wrong</h1>
          <p className="mt-2 text-sm leading-relaxed text-ink-500">
            The page could not be displayed. Your session is saved on the server,
            so nothing you have entered has been lost.
          </p>
          <p className="mt-3 rounded border border-ink-200 bg-ink-50 px-3 py-2 text-left font-mono text-xs text-ink-700">
            {this.state.error.message}
          </p>
          <div className="mt-5 flex gap-3">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="flex-1 rounded-lg bg-ink-700 px-4 py-2 text-sm font-semibold text-white hover:bg-ink-900"
            >
              Reload the page
            </button>
            <button
              type="button"
              onClick={() => {
                window.location.href = "/";
              }}
              className="flex-1 rounded-lg border border-ink-200 px-4 py-2 text-sm font-semibold text-ink-700 hover:bg-ink-50"
            >
              Start again
            </button>
          </div>
        </div>
      </div>
    );
  }
}
