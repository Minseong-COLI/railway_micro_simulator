import { Component } from 'react';

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, errorInfo) {
    this.setState({ errorInfo });
    console.error('[ErrorBoundary]', error, errorInfo);
  }

  render() {
    if (!this.state.error) return this.props.children;

    const { error, errorInfo } = this.state;

    return (
      <div style={{
        height: '100%',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: 'var(--color-bg)',
        color: 'var(--color-text)',
        fontFamily: "'SF Mono', 'D2Coding', 'Consolas', monospace",
      }}>
        <div style={{
          maxWidth: 520,
          padding: 32,
          background: 'var(--color-surface)',
          borderRadius: 12,
          border: '1px solid var(--color-border)',
        }}>
          <div style={{ fontSize: 16, fontWeight: 700, color: 'var(--color-danger)', marginBottom: 12 }}>
            오류가 발생했습니다
          </div>
          <div style={{
            fontSize: 13, color: 'var(--color-danger)', marginBottom: 16,
            padding: '8px 12px', background: 'rgba(239,68,68,0.1)',
            borderRadius: 6, wordBreak: 'break-word',
          }}>
            {error?.message || String(error)}
          </div>
          {errorInfo?.componentStack && (
            <details style={{ marginBottom: 16 }}>
              <summary style={{ fontSize: 12, color: 'var(--color-text-muted)', cursor: 'pointer', marginBottom: 6 }}>
                상세 스택
              </summary>
              <pre style={{
                fontSize: 10, color: 'var(--color-text-secondary)', whiteSpace: 'pre-wrap',
                maxHeight: 200, overflow: 'auto',
                padding: 8, background: 'var(--color-bg)', borderRadius: 4,
              }}>
                {errorInfo.componentStack}
              </pre>
            </details>
          )}
          <button
            onClick={() => this.setState({ error: null, errorInfo: null })}
            style={{
              background: 'var(--color-primary)', color: '#fff', border: 'none',
              borderRadius: 6, padding: '8px 20px', fontSize: 13,
              fontWeight: 600, cursor: 'pointer',
            }}
          >
            다시 시도
          </button>
        </div>
      </div>
    );
  }
}
