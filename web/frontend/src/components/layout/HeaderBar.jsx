import useSimulationStore from '../../store/simulationStore';
import useThemeStore from '../../store/themeStore';
import { Loader2, Zap, Sun, Moon } from '../../utils/icons';

function calcProgress(simProgress, simTimeRange) {
  if (!simProgress?.sim_time || !simTimeRange?.start || !simTimeRange?.end) return null;
  const start = new Date(simTimeRange.start).getTime();
  const end = new Date(simTimeRange.end).getTime();
  const cur = new Date(simProgress.sim_time).getTime();
  if (end <= start || isNaN(start) || isNaN(end) || isNaN(cur)) return null;
  return Math.min(100, Math.max(0, ((cur - start) / (end - start)) * 100));
}

function fmtSimTime(iso) {
  if (!iso) return '';
  return iso.replace(/.*T/, '').replace(/\.\d+$/, '');
}

export default function HeaderBar() {
  const currentSimId = useSimulationStore((s) => s.currentSimId);
  const simStatus = useSimulationStore((s) => s.simStatus);
  const summary = useSimulationStore((s) => s.summary);
  const simParams = useSimulationStore((s) => s.simParams);
  const simulations = useSimulationStore((s) => s.simulations);
  const simProgress = useSimulationStore((s) => s.simProgress);
  const simTimeRange = useSimulationStore((s) => s.simTimeRange);

  const theme = useThemeStore((s) => s.theme);
  const toggleTheme = useThemeStore((s) => s.toggleTheme);

  const currentSim = simulations.find((s) => s.id === currentSimId);
  const params = currentSim?.params || simParams;
  const model = (params.model || '').toUpperCase();
  const date = params.date || '';
  const progress = calcProgress(simProgress, simTimeRange);

  const statusConfig = {
    idle:      { label: '대기',    color: 'var(--color-text-muted)',  dotColor: 'var(--color-text-muted)' },
    running:   { label: '실행 중', color: 'var(--color-primary)',     dotColor: 'var(--color-primary)' },
    completed: { label: '완료',    color: 'var(--color-success)',     dotColor: 'var(--color-success)' },
    failed:    { label: '실패',    color: 'var(--color-danger)',      dotColor: 'var(--color-danger)' },
  };
  const st = statusConfig[simStatus] || statusConfig.idle;

  return (
    <header style={{
      height: 'var(--header-height)',
      borderBottom: '1px solid var(--color-border)',
      background: 'var(--color-surface)',
      display: 'flex',
      alignItems: 'center',
      padding: '0 20px',
      gap: 16,
      fontSize: 13,
      flexShrink: 0,
      position: 'relative',
    }}>
      {/* Progress bar (bottom edge) */}
      {simStatus === 'running' && progress !== null && (
        <div style={{
          position: 'absolute',
          left: 0, bottom: 0,
          height: 2,
          width: `${progress}%`,
          background: 'linear-gradient(90deg, var(--color-primary), #60a5fa)',
          transition: 'width 0.3s ease-out',
        }} />
      )}

      {/* Status indicator */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <div
          className={`status-dot ${simStatus === 'running' ? 'status-dot--running' : ''}`}
          style={{ background: st.dotColor }}
        />
        {simStatus === 'running' && <Loader2 size={13} className="spinner" style={{ color: st.color }} />}
        <span style={{ color: st.color, fontWeight: 600, fontSize: 12 }}>
          {st.label}
        </span>
      </div>

      {/* Progress info */}
      {simStatus === 'running' && simProgress && (
        <>
          <Separator />
          {progress !== null && (
            <span className="mono" style={{ fontSize: 12, fontWeight: 700, color: 'var(--color-primary)' }}>
              {Math.round(progress)}%
            </span>
          )}
          <span className="mono" style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
            {fmtSimTime(simProgress.sim_time)}
          </span>
          <span style={{ fontSize: 11, color: 'var(--color-text-muted)' }}>
            {(simProgress.processed || 0).toLocaleString()} events
          </span>
        </>
      )}

      {/* Model + Date tag */}
      {currentSimId && (
        <>
          <Separator />
          <div style={{
            display: 'flex', alignItems: 'center', gap: 6,
            padding: '3px 10px',
            background: 'var(--color-bg)',
            borderRadius: 9999,
            fontSize: 12,
            color: 'var(--color-text-secondary)',
          }}>
            <Zap size={11} style={{ color: 'var(--color-primary)' }} />
            <span className="mono" style={{ fontWeight: 500 }}>
              {model}{date ? ` | ${date}` : ''}
            </span>
          </div>
        </>
      )}

      {/* Summary stats */}
      {summary && simStatus === 'completed' && (
        <>
          <Separator />
          <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
            <StatChip
              label="완주"
              value={`${summary.total_trains_completed ?? 0}/${summary.total_trains ?? summary.total_trains_completed ?? 0}`}
              color="var(--color-success)"
            />
            <StatChip
              label="정차"
              value={`${(summary.total_stops ?? 0).toLocaleString()}`}
            />
            <StatChip
              label="이벤트"
              value={(summary.total_events ?? 0).toLocaleString()}
            />
            {(summary.total_delay_alarms || 0) > 0 && (
              <StatChip label="지연" value={`${summary.total_delay_alarms}`} color="var(--color-warning)" />
            )}
            {(summary.total_incidents || 0) > 0 && (
              <StatChip label="이례" value={`${summary.total_incidents}`} color="var(--color-danger)" />
            )}
          </div>
        </>
      )}

      {/* Right spacer */}
      <div style={{ flex: 1 }} />

      {/* Sim ID */}
      {currentSimId && (
        <span className="mono" style={{
          fontSize: 11,
          color: 'var(--color-text-muted)',
          padding: '2px 8px',
          background: 'var(--color-bg)',
          borderRadius: 'var(--radius-sm)',
        }}>
          {currentSimId.slice(0, 8)}
        </span>
      )}

      {/* Theme toggle */}
      <button
        className="theme-toggle"
        onClick={toggleTheme}
        title={theme === 'dark' ? '라이트 모드' : '다크 모드'}
      >
        {theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}
      </button>
    </header>
  );
}

function StatChip({ label, value, color }) {
  return (
    <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
      {label}{' '}
      <b className="mono" style={{ color: color || 'var(--color-text)', fontWeight: 600 }}>
        {value}
      </b>
    </span>
  );
}

function Separator() {
  return (
    <span style={{
      width: 1,
      height: 18,
      background: 'var(--color-border)',
      flexShrink: 0,
    }} />
  );
}
