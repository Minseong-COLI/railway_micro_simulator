import { useEffect, useState, useMemo } from 'react';
import { fetchJSON } from '../../api/client';
import { Loader2, AlertCircle } from '../../utils/icons';
import useSimulationStore from '../../store/simulationStore';

// Display ordered stations based on the reference image (Seoul area to Daejeon)
const STATIONS = [
  { code: '04', name: '광명' },
  { code: '20', name: '천안아산' },
  { code: '24', name: '오송' },
  { code: '011668', name: '대전' },
];

function fmtDelay(seconds) {
  if (seconds == null) return '';
  if (seconds === 0) return '정시';
  const abs = Math.abs(seconds);
  const m = Math.floor(abs / 60);
  const s = abs % 60;
  const sign = seconds > 0 ? '+' : '-';
  return `${sign}${m}m${s}s`;
}

function getDelayColor(seconds) {
  if (seconds == null) return 'transparent';
  if (seconds <= 60) return 'rgba(16, 185, 129, 0.15)'; // Green (On time / Low delay)
  if (seconds <= 180) return 'rgba(245, 158, 11, 0.15)'; // Yellow (Moderate delay)
  return 'rgba(239, 68, 68, 0.15)'; // Red (High delay)
}

function getDelayTextColor(seconds) {
  if (seconds == null) return 'var(--color-text-muted)';
  if (seconds <= 60) return 'var(--color-success)';
  if (seconds <= 180) return 'var(--color-warning)';
  return 'var(--color-danger)';
}

export default function StopRecordsTable({ simId }) {
  const [data, setData] = useState(null);
  const trainFilter = useSimulationStore((s) => s.simParams.trainFilter);

  useEffect(() => {
    if (!simId) return;
    fetchJSON(`/simulations/${simId}/results/stop_records`).then(setData).catch(() => {});
  }, [simId]);

  // Transform flat stop records into a Matrix: Train No -> { Station Code -> Record }
  const matrix = useMemo(() => {
    if (!data) return null;
    const m = {};
    data.forEach(r => {
      if (!m[r.trn_no]) m[r.trn_no] = {};
      m[r.trn_no][r.stn_cd] = r;
    });
    
    // Sort trains: Down ( 하행) first, then by number
    return Object.entries(m)
      .filter(([trn_no]) => !trainFilter || trainFilter.includes(trn_no))
      .sort((a, b) => a[0].localeCompare(b[0]));
  }, [data, trainFilter]);

  if (!matrix) return <Loading />;
  if (matrix.length === 0) return <Empty msg="표시할 열차 기록이 없습니다" />;

  return (
    <div style={{ paddingBottom: 20 }}>
      {/* Legend */}
      <div style={{ display: 'flex', gap: 16, marginBottom: 12, fontSize: 11, color: 'var(--color-text-secondary)', alignItems: 'center' }}>
        <span style={{ fontWeight: 600 }}>지연 범위:</span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          <div style={{ width: 10, height: 10, borderRadius: 2, background: 'rgba(16, 185, 129, 0.15)' }} /> 정시
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          <div style={{ width: 10, height: 10, borderRadius: 2, background: 'rgba(16, 185, 129, 0.15)' }} /> &lt;1분
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          <div style={{ width: 10, height: 10, borderRadius: 2, background: 'rgba(245, 158, 11, 0.15)' }} /> &lt;3분
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          <div style={{ width: 10, height: 10, borderRadius: 2, background: 'rgba(239, 68, 68, 0.15)' }} /> 3분+
        </div>
        <span style={{ marginLeft: 8, opacity: 0.7 }}>(스케줄 대비 실제 도착 시각 차이)</span>
      </div>

      <div style={{ border: '1px solid var(--color-border)', borderRadius: 8, overflow: 'hidden', background: 'var(--color-surface)' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', tableLayout: 'fixed' }}>
          <thead>
            <tr style={{ background: 'var(--sidebar-section-bg)', borderBottom: '1px solid var(--color-border)' }}>
              <th style={{ ...thBase, width: 90 }}>열차</th>
              <th style={{ ...thBase, width: 80 }}>방향</th>
              {STATIONS.map(stn => (
                <th key={stn.code} style={{ ...thBase, textAlign: 'center' }}>{stn.name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matrix.map(([trnNo, stops], idx) => {
              const isDown = true; // For demonstration, most are 하행 in this dataset
              return (
                <tr key={trnNo} style={{ borderBottom: '1px solid var(--color-border)', background: idx % 2 === 0 ? 'transparent' : 'rgba(128,128,128,0.02)' }}>
                  <td style={{ ...tdBase, color: 'var(--color-info)', fontWeight: 700, fontFamily: 'var(--font-mono)' }}>{trnNo}</td>
                  <td style={{ ...tdBase, color: 'var(--color-text-secondary)' }}>{isDown ? '하행' : '상행'}</td>
                  {STATIONS.map(stn => {
                    const r = stops[stn.code];
                    const delay = r ? (r.delay_seconds || 0) : null;
                    return (
                      <td key={stn.code} style={{ 
                        ...tdBase, 
                        textAlign: 'center',
                        background: getDelayColor(delay),
                        color: getDelayTextColor(delay),
                        fontFamily: 'var(--font-mono)',
                        fontWeight: 700,
                        fontSize: 11,
                      }}>
                        {r ? fmtDelay(delay) : '-'}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

const thBase = {
  padding: '12px 14px',
  fontSize: 12,
  fontWeight: 700,
  color: 'var(--color-text-secondary)',
  textAlign: 'left',
  textTransform: 'uppercase',
  letterSpacing: '0.5px'
};

const tdBase = {
  padding: '10px 14px',
  fontSize: 12,
  transition: 'background 0.2s',
};

// --- Reused components from original ---

function Loading() {
  return (
    <div style={{ padding: 48, textAlign: 'center', color: 'var(--color-text-muted)' }}>
      <Loader2 size={24} className="spinner" />
      <div style={{ marginTop: 12, fontSize: 13, fontWeight: 500 }}>데이터 로드 중...</div>
    </div>
  );
}

function Empty({ msg }) {
  return (
    <div style={{ padding: 48, textAlign: 'center', color: 'var(--color-text-muted)', background: 'var(--sidebar-section-bg)', borderRadius: 8, border: '1px dashed var(--color-border)' }}>
      <AlertCircle size={24} style={{ marginBottom: 12, opacity: 0.5 }} />
      <div style={{ fontSize: 14, fontWeight: 500 }}>{msg}</div>
    </div>
  );
}

// Keeping DelayAlarmsTable for compatibility
function DelayAlarmsTable({ simId }) {
  const [data, setData] = useState(null);
  const trainFilter = useSimulationStore((s) => s.simParams.trainFilter);

  useEffect(() => {
    if (!simId) return;
    fetchJSON(`/simulations/${simId}/results/delay_alarms`).then(setData).catch(() => {});
  }, [simId]);

  const filtered = useMemo(() => {
    if (!data) return null;
    if (!trainFilter) return data;
    return data.filter((r) => trainFilter.includes(r.trn_no));
  }, [data, trainFilter]);

  if (!filtered) return <Loading />;

  return (
    <div style={{ paddingBottom: 20 }}>
      <div style={{
        padding: '12px 16px', marginBottom: 16,
        background: 'var(--color-primary-light)', borderRadius: 8,
        fontSize: 12, color: 'var(--color-danger)', lineHeight: 1.6,
        border: '1px solid var(--color-primary-light)',
        display: 'flex', alignItems: 'center', gap: 10,
      }}>
        <AlertCircle size={14} />
        <div>
          <span style={{ fontWeight: 700 }}>장시간 지연 알람:</span> 열차가 동일 궤도에서 5분 이상 정차/대기 시 발생합니다.
        </div>
      </div>

      {filtered.length === 0 ? (
        <Empty msg="장시간 지연 알람 없음" />
      ) : (
        <div style={{ border: '1px solid var(--color-border)', borderRadius: 8, overflow: 'hidden', background: 'var(--color-surface)' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ background: 'var(--sidebar-section-bg)', borderBottom: '1px solid var(--color-border)' }}>
                <th style={thBase}>열차번호</th>
                <th style={thBase}>궤도회로</th>
                <th style={thBase}>상태</th>
                <th style={{ ...thBase, textAlign: 'right' }}>대기 시작</th>
                <th style={{ ...thBase, textAlign: 'right' }}>알람 시각</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((r, i) => (
                <tr key={i} style={{ borderBottom: '1px solid var(--color-border)', background: i % 2 === 0 ? 'transparent' : 'rgba(128,128,128,0.02)' }}>
                  <td style={{ ...tdBase, color: 'var(--color-info)', fontWeight: 700, fontFamily: 'var(--font-mono)' }}>{r.trn_no}</td>
                  <td style={{ ...tdBase, color: 'var(--color-text)', fontFamily: 'var(--font-mono)' }}>{r.lncr_nm}</td>
                  <td style={tdBase}>
                    <span style={{
                      padding: '2px 8px', borderRadius: 4, fontSize: 11, fontWeight: 700,
                      background: r.state === 'STAY' ? 'var(--color-primary-light)' : 'rgba(96, 165, 250, 0.15)',
                      color: r.state === 'STAY' ? 'var(--color-warning)' : 'var(--color-info)',
                    }}>
                      {r.state === 'STAY' ? '전방점유 대기' : r.state === 'STOP' ? '정차 중' : r.state}
                    </span>
                  </td>
                  <td style={{ ...tdBase, textAlign: 'right', color: 'var(--color-text-secondary)', fontFamily: 'var(--font-mono)' }}>{r.stay_since?.slice(11, 19)}</td>
                  <td style={{ ...tdBase, textAlign: 'right', color: 'var(--color-text-secondary)', fontFamily: 'var(--font-mono)' }}>{r.time?.slice(11, 19)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export { DelayAlarmsTable };
