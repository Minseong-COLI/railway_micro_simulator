import { useEffect, useState, useCallback } from 'react';
import { fetchJSON } from '../../api/client';
import { Loader2, Search, ChevronLeft, ChevronRight } from '../../utils/icons';

const PAGE_SIZE = 100;

const TYPE_LABELS = {
  LNCR_PASS: '궤도통과',
  STAY_START: '대기시작',
  STAY_END: '대기종료',
  STATION_STOP: '정차',
  STATION_DEPART: '출발',
  TRAIN_END: '운행종료',
  INCIDENT_START: '이례시작',
  INCIDENT_END: '이례종료',
};

function fmtTime(iso) {
  if (!iso) return '';
  return iso.replace(/.*T/, '').replace(/\.\d+$/, '');
}

export default function EventLogTable({ simId }) {
  const [data, setData] = useState(null);
  const [offset, setOffset] = useState(0);
  const [trainFilter, setTrainFilter] = useState('');
  const [loading, setLoading] = useState(false);

  const load = useCallback(() => {
    if (!simId) return;
    setLoading(true);
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(offset),
    });
    if (trainFilter.trim()) params.set('trains', trainFilter.trim());
    fetchJSON(`/simulations/${simId}/results/event_log?${params}`)
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [simId, offset, trainFilter]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { setOffset(0); }, [trainFilter]);

  const total = data?.total || 0;
  const events = data?.events || [];
  const maxPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);
  const currentPage = Math.floor(offset / PAGE_SIZE);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      {/* Filter bar */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, flexShrink: 0 }}>
        <Search size={14} style={{ color: 'var(--color-text-muted)' }} />
        <input
          type="text"
          placeholder="열차 필터 (쉼표 구분: A0001,A0002)"
          value={trainFilter}
          onChange={(e) => setTrainFilter(e.target.value)}
          style={{ flex: 1, fontSize: 12 }}
        />
        <span style={{ fontSize: 11, color: 'var(--color-text-muted)' }}>
          총 {total.toLocaleString()}건
        </span>
      </div>

      {/* Table */}
      <div style={{ flex: 1, overflow: 'auto', position: 'relative' }}>
        {loading && (
          <>
            <div style={{
              position: 'absolute', inset: 0, background: 'var(--color-surface)', opacity: 0.7, zIndex: 5,
            }} />
            <div style={{
              position: 'absolute', inset: 0,
              display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 6,
              pointerEvents: 'none',
            }}>
              <Loader2 size={18} className="spinner" />
            </div>
          </>
        )}
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr>
              <Th>시각</Th>
              <Th>타입</Th>
              <Th>열차</Th>
              <Th>궤도</Th>
            </tr>
          </thead>
          <tbody>
            {events.map((e, i) => (
              <tr key={i} style={i % 2 ? { background: 'var(--color-bg)' } : undefined}>
                <td style={tdMono}>{fmtTime(e.time)}</td>
                <td style={tdStyle}><TypeBadge type={e.type} /></td>
                <td style={tdMono}>{e.trn_no || ''}</td>
                <td style={tdMono}>{e.lncr_nm || ''}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {events.length === 0 && !loading && (
          <div style={{ padding: 24, textAlign: 'center', color: 'var(--color-text-muted)', fontSize: 13 }}>
            이벤트 없음
          </div>
        )}
      </div>

      {/* Pagination */}
      {total > PAGE_SIZE && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8, padding: '8px 0', flexShrink: 0 }}>
          <button
            className="btn btn-sm btn-icon"
            disabled={currentPage === 0}
            onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
          >
            <ChevronLeft size={14} />
          </button>
          <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
            {currentPage + 1} / {maxPage + 1}
          </span>
          <button
            className="btn btn-sm btn-icon"
            disabled={currentPage >= maxPage}
            onClick={() => setOffset(offset + PAGE_SIZE)}
          >
            <ChevronRight size={14} />
          </button>
        </div>
      )}
    </div>
  );
}

function TypeBadge({ type }) {
  const colors = {
    LNCR_PASS: 'badge-neutral',
    STAY_START: 'badge-warning',
    STAY_END: 'badge-info',
    STATION_STOP: 'badge-info',
    STATION_DEPART: 'badge-success',
    TRAIN_END: 'badge-success',
    INCIDENT_START: 'badge-danger',
    INCIDENT_END: 'badge-warning',
  };
  return (
    <span className={`badge ${colors[type] || 'badge-neutral'}`}>
      {TYPE_LABELS[type] || type}
    </span>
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

const tdStyle = { padding: '3px 10px', fontSize: 12, borderBottom: '1px solid var(--color-border-light)' };
const tdMono = { ...tdStyle, fontFamily: 'var(--font-mono)' };
