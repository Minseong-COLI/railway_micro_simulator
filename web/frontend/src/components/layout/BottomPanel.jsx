import { useState } from 'react';
import { ChevronUp, ChevronDown } from '../../utils/icons';
import useSimulationStore from '../../store/simulationStore';
import EventLogTable from '../results/EventLogTable';

export default function BottomPanel() {
  const [open, setOpen] = useState(false);
  const simId = useSimulationStore((s) => s.currentSimId);
  const simStatus = useSimulationStore((s) => s.simStatus);

  if (!simId || simStatus !== 'completed') return null;

  return (
    <div style={{
      borderTop: '1px solid var(--color-border)',
      background: 'var(--color-surface)',
      flexShrink: 0,
    }}>
      {/* Toggle bar */}
      <button
        onClick={() => setOpen(!open)}
        style={{
          width: '100%',
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          padding: '6px 12px',
          fontSize: 12,
          fontWeight: 600,
          color: 'var(--color-text-secondary)',
          background: 'none',
          border: 'none',
          cursor: 'pointer',
        }}
      >
        {open ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
        이벤트 로그
      </button>

      {/* Content */}
      {open && (
        <div style={{ padding: '0 12px 12px', maxHeight: 280, overflow: 'auto' }}>
          <EventLogTable simId={simId} />
        </div>
      )}
    </div>
  );
}
