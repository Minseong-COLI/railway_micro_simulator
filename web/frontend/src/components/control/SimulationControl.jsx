import useSimulationStore from '../../store/simulationStore';
import { Play, Loader2 } from '../../utils/icons';

export default function SimulationControl() {
  const simParams = useSimulationStore((s) => s.simParams);
  const setSimParam = useSimulationStore((s) => s.setSimParam);
  const simStatus = useSimulationStore((s) => s.simStatus);
  const incidents = useSimulationStore((s) => s.incidents);
  const runSimulation = useSimulationStore((s) => s.runSimulation);
  const simError = useSimulationStore((s) => s.simError);
  const simProgress = useSimulationStore((s) => s.simProgress);
  const isRunning = simStatus === 'running';

  return (
    <div style={{ padding: '8px 12px 12px' }}>
      {/* Model */}
      <div style={{ marginBottom: 8 }}>
        <label className="label">예측 모델</label>
        <select
          value={simParams.model}
          onChange={(e) => setSimParam('model', e.target.value)}
          style={{ width: '100%' }}
        >
          <option value="random">Random</option>
          <option value="lstm">LSTM</option>
        </select>
      </div>

      {/* Seed — only for Random model */}
      {simParams.model === 'random' && (
        <div style={{ marginBottom: 8 }}>
          <label className="label">시드 (Seed)</label>
          <input
            type="number"
            value={simParams.seed ?? ''}
            onChange={(e) => setSimParam('seed', e.target.value ? Number(e.target.value) : null)}
            style={{ width: '100%' }}
          />
        </div>
      )}

      {/* Date */}
      <div style={{ marginBottom: 8 }}>
        <label className="label">시뮬레이션 날짜</label>
        <input
          type="date"
          value={simParams.date}
          onChange={(e) => setSimParam('date', e.target.value)}
          style={{ width: '100%' }}
        />
      </div>

      {/* Incident count info */}
      {incidents.length > 0 && (
        <div style={{
          marginBottom: 8,
          padding: '6px 8px',
          background: 'rgba(251, 191, 36, 0.12)',
          border: '1px solid rgba(251, 191, 36, 0.25)',
          borderRadius: 'var(--radius-sm)',
          fontSize: 12,
          color: 'var(--color-warning)',
        }}>
          이례상황 {incidents.length}건 설정됨
        </div>
      )}

      {/* Run button */}
      <button
        className="btn btn-primary"
        style={{ width: '100%', justifyContent: 'center' }}
        onClick={runSimulation}
        disabled={isRunning}
      >
        {isRunning ? (
          <><Loader2 size={14} className="spinner" /> 실행 중...</>
        ) : (
          <><Play size={14} /> 시뮬레이션 실행</>
        )}
      </button>

      {/* Progress bar */}
      {isRunning && simProgress && (
        <div style={{ marginTop: 8 }}>
          <div style={{
            fontSize: 11,
            color: 'var(--color-text-secondary)',
            marginBottom: 4,
            display: 'flex',
            justifyContent: 'space-between',
          }}>
            <span>{simProgress.processed.toLocaleString()} events</span>
            <span>{simProgress.sim_time || ''}</span>
          </div>
          <div style={{
            height: 4,
            background: 'var(--color-border)',
            borderRadius: 2,
            overflow: 'hidden',
          }}>
            <div style={{
              height: '100%',
              background: 'var(--color-primary)',
              borderRadius: 2,
              transition: 'width 0.3s ease',
              width: `${Math.min(100, (simProgress.processed / 50000) * 100)}%`,
            }} />
          </div>
        </div>
      )}

      {/* Error */}
      {simError && (
        <div style={{
          marginTop: 8,
          padding: '6px 8px',
          background: 'rgba(239, 68, 68, 0.12)',
          border: '1px solid rgba(239, 68, 68, 0.25)',
          borderRadius: 'var(--radius-sm)',
          fontSize: 11,
          color: 'var(--color-danger)',
          maxHeight: 80,
          overflow: 'auto',
        }}>
          {simError}
        </div>
      )}
    </div>
  );
}
