import { AlertTriangle } from 'lucide-react'
import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props {
  children: ReactNode
}

interface State {
  error: Error | null
}

/**
 * Last-resort guard so an unexpected render error shows a recoverable screen instead of a blank
 * page. Individual screens still handle their own API errors; this only catches programming or
 * contract failures that would otherwise unmount the whole tree.
 */
export class ErrorBoundary extends Component<Props, State> {
  override state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    // Kept intentionally minimal: no user data, no request payloads.
    console.error('render_error', error.message, info.componentStack?.split('\n')[1]?.trim())
  }

  private reset = () => this.setState({ error: null })

  override render(): ReactNode {
    const { error } = this.state
    if (!error) return this.props.children

    return (
      <div className="mx-auto max-w-xl px-4 py-16">
        <div className="card card-pad text-center">
          <span className="mx-auto grid size-11 place-items-center rounded-2xl bg-danger-50 text-danger-600">
            <AlertTriangle className="size-5" aria-hidden="true" />
          </span>
          <h1 className="mt-3 text-lg font-semibold text-ink-900">This page could not be displayed</h1>
          <p className="mt-2 text-sm leading-relaxed text-ink-500">
            Something in the interface failed unexpectedly. Your saved prediction is still in this
            session; retrying usually clears it.
          </p>
          <div className="mt-4 flex justify-center gap-2">
            <button type="button" className="btn-primary" onClick={this.reset}>
              Try again
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                window.location.href = '/'
              }}
            >
              Back to overview
            </button>
          </div>
        </div>
      </div>
    )
  }
}
