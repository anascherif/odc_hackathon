import { Component as ReactComponent } from 'react'
import 'boosted/dist/css/boosted.min.css'
import 'maplibre-gl/dist/maplibre-gl.css'
import '../src/styles/globals.css'
import { StoreProvider } from '../src/state/store'

class ErrorBoundary extends ReactComponent {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }
  static getDerivedStateFromError(error) {
    return { error }
  }
  componentDidCatch(error, info) {
    console.error('Unhandled error in the React tree', error, info)
  }
  render() {
    if (this.state.error) {
      return (
        <div className="alert alert-danger m-4" role="alert">
          <strong>This screen failed to render.</strong> {String(this.state.error.message || this.state.error)}
          <div><button type="button" className="btn btn-sm btn-outline-secondary mt-2" onClick={() => this.setState({ error: null })}>Retry</button></div>
        </div>
      )
    }
    return this.props.children
  }
}

export default function App({ Component, pageProps }) {
  return (
    <StoreProvider>
      <ErrorBoundary>
        <Component {...pageProps} />
      </ErrorBoundary>
    </StoreProvider>
  )
}
