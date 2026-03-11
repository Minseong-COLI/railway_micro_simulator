import { useEffect, useState } from 'react';
import { fetchJSON } from '../../api/client';
import { Loader2, AlertTriangle } from '../../utils/icons';

const TYPE_LABELS = {
  EMERGENCY_STOP: '비상정차',
  TC_FAULT: '궤도장애',
  SPEED_RESTRICT: '서행운전',
};

const TYPE_COLORS = {
  EMERGENCY_STOP: 'badge-danger',
  TC_FAULT: 'badge-warning',
  SPEED_RESTRICT: 'badge-info',
};

const PHASE_LABELS = {
  START: '시작',
  END: '종료',
};

function fmtTime(iso) {
  if (!iso) return '';
  return iso.replace(/.*T/, '').replace(/\.\d+$/, '');
}

function targetText(r) {
  if (r.target_train) return r.target_train;
  if (r.target_tc) return r.target_tc;
  if (r.target_tcs && r.target_tcs.length > 0) {
    return r.target_tcs.length > 2
      ? r.target_tcs.slice(0, 2).join(', ') + ` 외 ${r.target_tcs.length - 2}`
      : r.target_tcs.join(', ');
  }
  return '';
}

export default function IncidentLogTable({ simId }) {
  const [data, setData] = useState(null);

  useEffect(() => {
    if (!simId) return;
    fetchJSON(`/simulations/${simId}/results/incident_log`).then(setData).catch(() => {});
  }, [simId]);

  if (!data) {
    return (
      <div style={{ padding: 24, textAlign: 'center', color: 'var(--color-text-muted)' }}>
        <Loader2 size={18} className="spinner" />
      </div>
    );
  }

  if (data.length === 0) {
    return (
      <div style={{ padding: 24, textAlign: 'center', color: 'var(--color-text-muted)', fontSize: 13 }}>
        이례상황 이력 없음 (시뮬레이션에 이례상황이 설정되지 않았습니다)
      </div>
    );
  }

  return (
    <table style={{ width: '100%', borderCollapse: 'collapse' }}>
      <thead>
        <tr>
          <Th>시각</Th>
          <Th>구분</Th>
          <Th>유형</Th>
          <Th>대상</Th>
          <Th>설명</Th>
        </tr>
      </thead>
      <tbody>
        {data.map((r, i) => {
          const isStart = r.phase === 'START';
          return (
            <tr key={i} style={i % 2 ? { background: 'var(--color-bg)' } : undefined}>
              <td style={tdMono}>{fmtTime(r.time)}</td>
              <td style={tdStyle}>
                <span className={`badge ${isStart ? 'badge-danger' : 'badge-success'}`}>
                  {PHASE_LABELS[r.phase] || r.phase}
                </span>
              </td>
              <td style={tdStyle}>
                <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                  <AlertTriangle size={12} style={{ color: 'var(--color-warning)' }} />
                  <span className={`badge ${TYPE_COLORS[r.type] || 'badge-neutral'}`}>
                    {TYPE_LABELS[r.type] || r.type}
                  </span>
                </span>
              </td>
              <td style={tdMono}>{targetText(r)}</td>
              <td style={tdStyle}>{r.description || ''}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Th({ children }) {
  return (
    <th style={{
      textAlign: 'left', padding: '6px 10px', fontSize: 11,
      fontWeight: 600, color: 'var(--color-text-secondary)',
      borderBottom: '2px solid var(--color-border)',
      position: 'sticky', top: 0, background: 'var(--color-surface)',
      zIndex: 1,
    }}>
      {children}
    </th>
  );
}

const tdStyle = { padding: '4px 10px', fontSize: 12, borderBottom: '1px solid var(--color-border-light)' };
const tdMono = { ...tdStyle, fontFamily: 'var(--font-mono)' };
