import { useState, useRef, useCallback } from 'react';
import { formatTime, formatDuration } from '../../utils/time';
import { X, Train, Clock, AlertTriangle, MapPin, GripHorizontal } from '../../utils/icons';
import { getDirectionColor } from '../../utils/color';

export default function TrainDetailPanel({ tgData, trainNo, onClose }) {
  const trainData = tgData?.trains?.[trainNo];
  const [pos, setPos] = useState({ x: null, y: 12 });
  const dragRef = useRef(null);

  const onDragStart = useCallback((e) => {
    e.preventDefault();
    const el = dragRef.current?.parentElement;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const offsetX = e.clientX - rect.left;
    const offsetY = e.clientY - rect.top;
    const parentRect = el.parentElement.getBoundingClientRect();

    const onMove = (ev) => {
      const nx = ev.clientX - parentRect.left - offsetX;
      const ny = ev.clientY - parentRect.top - offsetY;
      setPos({
        x: Math.max(0, Math.min(nx, parentRect.width - rect.width)),
        y: Math.max(0, Math.min(ny, parentRect.height - rect.height)),
      });
    };
    const onUp = () => {
      document.removeEventListener('mousemove', onMove);
      document.removeEventListener('mouseup', onUp);
    };
    document.addEventListener('mousemove', onMove);
    document.addEventListener('mouseup', onUp);
  }, []);

  if (!trainData) return null;

  const { direction, points, stops } = trainData;
  const color = getDirectionColor(direction);

  const firstTime = points[0]?.time;
  const lastTime = points[points.length - 1]?.time;
  let durationSec = null;
  if (firstTime && lastTime) {
    durationSec = (new Date(lastTime) - new Date(firstTime)) / 1000;
  }

  const relatedIncidents = (tgData.incidents || []).filter(
    (inc) => inc.target_train === trainNo
  );

  return (
    <div style={{
      position: 'absolute',
      top: pos.y,
      right: pos.x === null ? 12 : undefined,
      left: pos.x !== null ? pos.x : undefined,
      width: 260,
      maxHeight: 'calc(100% - 24px)',
      overflow: 'auto',
      background: 'var(--color-surface)',
      border: '1px solid var(--color-border)',
      borderRadius: 'var(--radius-md)',
      boxShadow: 'var(--shadow-lg, 0 8px 24px rgba(0,0,0,0.15))',
      zIndex: 10,
      backdropFilter: 'blur(8px)',
      opacity: 0.95,
    }}>
      {/* Draggable header */}
      <div
        ref={dragRef}
        onMouseDown={onDragStart}
        style={{
          display: 'flex', alignItems: 'center', gap: 6,
          padding: '8px 10px',
          borderBottom: '1px solid var(--color-border-light)',
          cursor: 'grab',
          userSelect: 'none',
        }}
      >
        <GripHorizontal size={12} style={{ color: 'var(--color-text-muted)', flexShrink: 0 }} />
        <Train size={14} style={{ color }} />
        <span style={{ fontWeight: 600, fontSize: 13 }}>{trainNo}</span>
        <span className="badge badge-neutral" style={{ fontSize: 9 }}>
          {direction === 'DOWN' ? '하행' : '상행'}
        </span>
        <button className="btn-icon" style={{ marginLeft: 'auto', padding: 2 }} onClick={onClose}>
          <X size={14} />
        </button>
      </div>

      <div style={{ padding: '8px 10px' }}>
        {/* Summary */}
        <div style={{ fontSize: 11, lineHeight: 1.8, marginBottom: 8 }}>
          <div>
            <span style={{ color: 'var(--color-text-secondary)' }}>운행 </span>
            <span className="mono">{formatTime(firstTime)}</span>
            <span style={{ color: 'var(--color-text-muted)' }}> → </span>
            <span className="mono">{formatTime(lastTime)}</span>
            {durationSec != null && (
              <span style={{ color: 'var(--color-text-muted)', marginLeft: 6 }}>
                ({formatDuration(durationSec)})
              </span>
            )}
          </div>
        </div>

        {/* Stops */}
        {stops && stops.length > 0 && (
          <div style={{ marginBottom: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 4, marginBottom: 4 }}>
              <MapPin size={11} style={{ color: 'var(--color-text-secondary)' }} />
              <span style={{ fontSize: 10, fontWeight: 600, color: 'var(--color-text-secondary)' }}>정차 기록</span>
            </div>
            <table style={{ width: '100%', fontSize: 10, borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ color: 'var(--color-text-muted)' }}>
                  <th style={{ textAlign: 'left', padding: '1px 3px', fontWeight: 500 }}>역</th>
                  <th style={{ textAlign: 'right', padding: '1px 3px', fontWeight: 500 }}>도착</th>
                  <th style={{ textAlign: 'right', padding: '1px 3px', fontWeight: 500 }}>출발</th>
                </tr>
              </thead>
              <tbody>
                {stops.map((s, i) => (
                  <tr key={i}>
                    <td style={{ padding: '1px 3px' }}>{s.stn_nm}</td>
                    <td className="mono" style={{ padding: '1px 3px', textAlign: 'right' }}>
                      {formatTime(s.arrival)}
                    </td>
                    <td className="mono" style={{ padding: '1px 3px', textAlign: 'right' }}>
                      {formatTime(s.departure)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Incidents */}
        {relatedIncidents.length > 0 && (
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 4, marginBottom: 4 }}>
              <AlertTriangle size={11} style={{ color: 'var(--color-warning)' }} />
              <span style={{ fontSize: 10, fontWeight: 600, color: 'var(--color-text-secondary)' }}>이례상황</span>
            </div>
            {relatedIncidents.map((inc, i) => (
              <div key={i} style={{ fontSize: 10, padding: '3px 0', borderTop: i > 0 ? '1px solid var(--color-border-light)' : 'none' }}>
                <div style={{ fontWeight: 500 }}>
                  {inc.type === 'EMERGENCY_STOP' && '비상정차'}
                  {inc.type === 'TC_FAULT' && '궤도장애'}
                  {inc.type === 'SPEED_RESTRICT' && '서행운전'}
                </div>
                <div className="mono" style={{ color: 'var(--color-text-secondary)' }}>
                  {formatTime(inc.trigger_time)} ~ {formatTime(inc.end_time)}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
