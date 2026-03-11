import { X, Train } from '../../utils/icons';

export default function LSInfoPanel({ trainNo, stateAt, onClose }) {
  const train = (stateAt?.trains || []).find((t) => t.trn_no === trainNo);
  if (!train) return null;

  const color = train.direction === 'DOWN' ? '#3b82f6' : '#ef4444';

  // Check if emergency stopped
  const isEmergency = (stateAt?.active_incidents || []).some(
    (inc) => inc.type === 'EMERGENCY_STOP' && inc.target_train === trainNo
  );

  return (
    <div style={{
      position: 'absolute',
      top: 8,
      left: 8,
      background: 'var(--color-surface)',
      border: '1px solid var(--color-border)',
      borderRadius: 8,
      padding: 12,
      minWidth: 200,
      zIndex: 10,
      boxShadow: 'var(--shadow-md)',
    }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
        <Train size={14} style={{ color }} />
        <span style={{ fontWeight: 600, fontSize: 14, color: 'var(--color-text)' }}>{trainNo}</span>
        <span style={{
          fontSize: 10,
          padding: '1px 6px',
          borderRadius: 4,
          background: train.direction === 'DOWN' ? 'rgba(59,130,246,0.2)' : 'rgba(239,68,68,0.2)',
          color,
        }}>
          {train.direction === 'DOWN' ? '하행' : '상행'}
        </span>
        {isEmergency && (
          <span style={{
            fontSize: 10, padding: '1px 6px', borderRadius: 4,
            background: 'rgba(239,68,68,0.3)', color: '#ef4444',
            animation: 'pulse 1.5s ease-in-out infinite',
          }}>
            비상정차
          </span>
        )}
        <button
          onClick={onClose}
          style={{
            marginLeft: 'auto', background: 'none', border: 'none',
            color: 'var(--color-text-muted)', cursor: 'pointer', padding: 2,
          }}
        >
          <X size={14} />
        </button>
      </div>

      {/* Info rows */}
      <div style={{ fontSize: 12, lineHeight: 2 }}>
        <Row label="상태" value={train.state === 'RUNNING' ? '주행 중' : '완료'} />
        <Row label="궤도" value={train.lncr_nm} mono />
        <Row label="위치" value={`${train.distance_km} km`} mono />
      </div>
    </div>
  );
}

function Row({ label, value, mono }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
      <span style={{ color: 'var(--color-text-muted)' }}>{label}</span>
      <span style={{
        color: 'var(--color-text)',
        fontFamily: mono ? "'SF Mono', 'Consolas', monospace" : 'inherit',
      }}>
        {value}
      </span>
    </div>
  );
}
