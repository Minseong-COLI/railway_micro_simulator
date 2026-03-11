import { useEffect, useState } from 'react';
import { fetchJSON } from '../../api/client';
import { Loader2, AlertTriangle, Train, Clock } from '../../utils/icons';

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

function fmtDelay(sec) {
  if (!sec) return '0초';
  const abs = Math.abs(sec);
  if (abs < 60) return `${sec}초`;
  const m = Math.floor(abs / 60);
  const s = abs % 60;
  const sign = sec < 0 ? '-' : '';
  return s > 0 ? `${sign}${m}분 ${s}초` : `${sign}${m}분`;
}

function fmtTime(iso) {
  if (!iso) return '';
  return iso.replace(/.*T/, '').replace(/\.\d+$/, '');
}

export default function DelayPropagation({ simId, onTrainClick }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!simId) return;
    setLoading(true);
    fetchJSON(`/simulations/${simId}/results/delay_propagation`)
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [simId]);

  if (loading) {
    return (
      <div style={{ padding: 24, textAlign: 'center', color: 'var(--color-text-muted)' }}>
        <Loader2 size={18} className="spinner" />
      </div>
    );
  }

  if (!data) {
    return (
      <div style={{ padding: 24, textAlign: 'center', color: 'var(--color-text-muted)', fontSize: 13 }}>
        데이터 없음
      </div>
    );
  }

  const { incidents, overall } = data;

  if (incidents.length === 0) {
    return (
      <div style={{ padding: 24, textAlign: 'center', color: 'var(--color-text-muted)', fontSize: 13 }}>
        이례상황이 없어 전파 분석을 수행할 수 없습니다.
        <div style={{ marginTop: 8, fontSize: 12 }}>
          이례상황을 설정하고 시뮬레이션을 실행하세요.
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 16 }}>
      {/* Overall stats */}
      <div style={{
        display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))',
        gap: 8, flexShrink: 0,
      }}>
        <StatCard label="전체 열차" value={overall.total_trains} unit="편" />
        <StatCard label="지연 열차" value={overall.trains_with_delay} unit="편"
          color={overall.trains_with_delay > 0 ? 'var(--color-warning)' : undefined} />
        <StatCard label="평균 지연" value={fmtDelay(overall.avg_delay_sec)}
          color={overall.avg_delay_sec > 180 ? 'var(--color-danger)' : undefined} />
        <StatCard label="최대 지연" value={fmtDelay(overall.max_delay_sec)}
          color={overall.max_delay_sec > 300 ? 'var(--color-danger)' : undefined} />
      </div>

      {/* Per-incident analysis */}
      <div style={{ flex: 1, overflow: 'auto', minHeight: 0 }}>
        {incidents.map((inc, idx) => (
          <IncidentCard key={idx} incident={inc} index={idx + 1} onTrainClick={onTrainClick} />
        ))}
      </div>
    </div>
  );
}

function IncidentCard({ incident, index, onTrainClick }) {
  const [expanded, setExpanded] = useState(true);

  return (
    <div style={{
      marginBottom: 12,
      border: '1px solid var(--color-border)',
      borderRadius: 'var(--radius)',
      overflow: 'hidden',
    }}>
      {/* Incident header */}
      <div
        style={{
          padding: '10px 12px',
          background: 'rgba(239, 68, 68, 0.08)',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          gap: 8,
        }}
        onClick={() => setExpanded(!expanded)}
      >
        <AlertTriangle size={16} style={{ color: 'var(--color-danger)', flexShrink: 0 }} />
        <div style={{ flex: 1 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 2 }}>
            <span style={{ fontWeight: 700, fontSize: 13 }}>이례 #{index}</span>
            <span className={`badge ${TYPE_COLORS[incident.type] || 'badge-neutral'}`}>
              {TYPE_LABELS[incident.type] || incident.type}
            </span>
            <span className="mono" style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
              {fmtTime(incident.trigger_time)}
            </span>
          </div>
          <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
            대상: <span className="mono" style={{ fontWeight: 500 }}>{incident.target || '-'}</span>
            {' | '}지속: <span className="mono">{fmtDelay(incident.duration_seconds)}</span>
            {incident.affected_direction && (
              <span> | 방향: <span className="mono" style={{ fontWeight: 500 }}>
                {incident.affected_direction.map((d) => d === 'DOWN' ? '하행' : '상행').join('/')}
              </span></span>
            )}
          </div>
        </div>
        <div style={{ textAlign: 'right', flexShrink: 0 }}>
          <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--color-danger)', fontFamily: 'var(--font-mono)' }}>
            {incident.affected_count}
          </div>
          <div style={{ fontSize: 10, color: 'var(--color-text-muted)' }}>영향 열차</div>
        </div>
      </div>

      {/* Affected trains */}
      {expanded && incident.affected_trains.length > 0 && (
        <div style={{ padding: '0 0 4px' }}>
          {/* Impact summary bar */}
          <div style={{
            display: 'flex', gap: 16, padding: '8px 12px',
            borderBottom: '1px solid var(--color-border-light)',
            fontSize: 11, color: 'var(--color-text-secondary)',
          }}>
            <span>영향 <strong>{incident.affected_count}편</strong></span>
            {incident.stay_confirmed > 0 && (
              <span>STAY 확인 <strong>{incident.stay_confirmed}편</strong></span>
            )}
            <span>평균 신규지연 <strong className="mono">{fmtDelay(incident.avg_delay_sec)}</strong></span>
            <span>최대 <strong className="mono">{fmtDelay(incident.max_delay_sec)}</strong></span>
          </div>

          {/* Train list */}
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr>
                <Th>열차</Th>
                <Th>방향</Th>
                <Th>첫 지연역</Th>
                <Th style={{ textAlign: 'right' }}>신규지연</Th>
                <Th style={{ textAlign: 'right' }}>기존</Th>
                <Th style={{ textAlign: 'center', width: 30 }}>STAY</Th>
                <Th style={{ textAlign: 'right' }}>지연바</Th>
              </tr>
            </thead>
            <tbody>
              {incident.affected_trains.slice(0, 20).map((t, i) => {
                const maxD = incident.max_delay_sec || 1;
                const pct = Math.min(100, ((t.new_delay_seconds || t.delay_seconds) / maxD) * 100);
                return (
                  <tr key={i} style={i % 2 ? { background: 'var(--color-bg)' } : undefined}>
                    <td style={tdMono}>
                      <button
                        onClick={() => onTrainClick?.(t.trn_no)}
                        style={{
                          background: 'none', border: 'none', cursor: 'pointer',
                          color: 'var(--color-primary)', fontFamily: 'var(--font-mono)',
                          fontSize: 12, fontWeight: 500, padding: 0,
                          textDecoration: 'underline',
                        }}
                      >
                        {t.trn_no}
                      </button>
                    </td>
                    <td style={{ ...tdStyle, fontSize: 11 }}>
                      <span style={{ color: t.direction === 'DOWN' ? 'var(--color-primary)' : 'var(--color-danger)' }}>
                        {t.direction === 'DOWN' ? '하' : '상'}
                      </span>
                    </td>
                    <td style={tdStyle}>{t.stn_nm}</td>
                    <td style={{ ...tdMono, textAlign: 'right', fontWeight: 500 }}>
                      {fmtDelay(t.new_delay_seconds || t.delay_seconds)}
                    </td>
                    <td style={{ ...tdMono, textAlign: 'right', fontSize: 11, color: 'var(--color-text-muted)' }}>
                      {t.baseline_delay ? fmtDelay(t.baseline_delay) : '-'}
                    </td>
                    <td style={{ ...tdStyle, textAlign: 'center', fontSize: 11 }}>
                      {t.had_stay ? '●' : ''}
                    </td>
                    <td style={{ ...tdStyle, textAlign: 'right', width: 80 }}>
                      <div style={{
                        height: 6, borderRadius: 3,
                        background: 'var(--color-border-light)',
                        overflow: 'hidden',
                      }}>
                        <div style={{
                          height: '100%',
                          width: `${pct}%`,
                          background: pct > 70 ? 'var(--color-danger)' : pct > 40 ? 'var(--color-warning)' : 'var(--color-info)',
                          borderRadius: 3,
                          transition: 'width 0.3s',
                        }} />
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {incident.affected_trains.length > 20 && (
            <div style={{ padding: '4px 12px', fontSize: 11, color: 'var(--color-text-muted)' }}>
              외 {incident.affected_trains.length - 20}편...
            </div>
          )}
        </div>
      )}

      {expanded && incident.affected_trains.length === 0 && (
        <div style={{ padding: '12px', fontSize: 12, color: 'var(--color-text-muted)', textAlign: 'center' }}>
          1분 이상 지연된 열차 없음
        </div>
      )}
    </div>
  );
}

function StatCard({ label, value, unit, color }) {
  return (
    <div style={{
      padding: '8px 10px', background: 'var(--color-bg)',
      borderRadius: 'var(--radius-sm)',
      border: '1px solid var(--color-border-light)',
    }}>
      <div style={{ fontSize: 10, color: 'var(--color-text-muted)' }}>{label}</div>
      <div style={{ fontSize: 16, fontWeight: 700, fontFamily: 'var(--font-mono)', color }}>
        {typeof value === 'number' ? value : value}
        {unit && <span style={{ fontSize: 11, fontWeight: 400, marginLeft: 2 }}>{unit}</span>}
      </div>
    </div>
  );
}

function Th({ children, style }) {
  return (
    <th style={{
      textAlign: 'left', padding: '4px 10px', fontSize: 10,
      fontWeight: 600, color: 'var(--color-text-secondary)',
      borderBottom: '1px solid var(--color-border-light)',
      ...style,
    }}>
      {children}
    </th>
  );
}

const tdStyle = { padding: '3px 10px', fontSize: 12, borderBottom: '1px solid var(--color-border-light)' };
const tdMono = { ...tdStyle, fontFamily: 'var(--font-mono)' };
