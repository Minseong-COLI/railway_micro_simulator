import Sidebar from './Sidebar';
import HeaderBar from './HeaderBar';

export default function AppShell({ children }) {
  return (
    <div style={{
      display: 'flex',
      height: '100vh',
      width: '100vw',
      overflow: 'hidden',
    }}>
      <Sidebar />
      <div style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}>
        <HeaderBar />
        <main style={{
          flex: 1,
          overflow: 'hidden',
          background: 'var(--color-bg)',
        }}>
          {children}
        </main>
      </div>
    </div>
  );
}
