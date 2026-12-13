import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export default class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error("Uncaught NutriLens Error:", error, errorInfo);
  }

  private handleReset = () => {
    try {
      localStorage.removeItem("nutrilense_user_profile");
      localStorage.removeItem("nutrilense_selected_profiles");
      localStorage.removeItem("nutrilense_profile_setup_done");
    } catch {
      // ignore
    }
    window.location.reload();
  };

  public render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-[#fbfcf9] text-ink font-body flex items-center justify-center p-4">
          <div className="max-w-md w-full rounded-3xl border border-forest-200 bg-white p-6 shadow-xl text-center space-y-4">
            <div className="h-16 w-16 mx-auto rounded-2xl bg-amber-50 border border-amber-200 flex items-center justify-center text-3xl">
              ⚠️
            </div>
            <h1 className="font-display text-2xl font-bold text-ink">
              NutriLens Recovery
            </h1>
            <p className="text-xs text-forest-700 leading-relaxed">
              We encountered a configuration display issue. You can restore default settings and reload NutriLens immediately.
            </p>
            {this.state.error?.message && (
              <p className="text-[11px] font-mono text-red-700 bg-red-50 p-2 rounded-lg border border-red-200">
                {this.state.error.message}
              </p>
            )}
            <button
              type="button"
              onClick={this.handleReset}
              className="w-full rounded-xl bg-forest-700 px-4 py-3 text-xs font-bold text-white shadow-md hover:bg-forest-800 transition-all hover:scale-[1.01]"
            >
              Reset Settings & Reload App
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
