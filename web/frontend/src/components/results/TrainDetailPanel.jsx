import { useEffect, useState } from 'react';
import { fetchJSON } from '../../api/client';
import { Loader2, X, Train, AlertTriangle, Clock, MapPin } from '../../utils/icons';

const TYPE_LABELS = {
  STAY_START: '대기 시작',
  STAY_END: '대기 종료',
  STATION_STOP: '정차',
  STATION_DEPART: '출발',
  TRAIN_END: '운행 종료',
  INCIDENT_START: '이례 시작',
  INCIDENT_END: '이례 종료',
};

function fmtTime(iso) {
  if (!iso) return '';
  return iso.replace(/.*T/, '').replace(/\.\d+$/, '');
}

function fmtDelay(sec) {
  if (sec === null || sec === undefined) return '';
  const sign = sec < 0 ? '-' : '+';
  const abs = Math.abs(sec);
  if (abs < 60) return `${sign}${abs}초`;
  const m = Math.floor(abs / 60);
  const s = abs % 60;
  return s > 0 ? `${sign}${m}분 ${s}초` : `${sign}${m}분`;
}

function delayBadgeClass(sec) {
  if (sec === null || sec === undefined) return '';
  if (sec <= 0) return 'badge-success';
  if (sec < 180) return 'badge-warning';
  return 'badge-danger';
}

export default function TrainDetailPanel({ simId, trainNo, onClose }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!simId || !trainNo) return;
    setLoading(true);
    fetchJSON(`/simulations/${simId}/results/train_detail/${trainNo}`)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [simId, trainNo]);

  if (!trainNo) return null;

  return (
    <div style={{
      position: 'fixed',
      right: 0,
      top: 0,
      bottom: 0,
      width: 380,
      background: 'var(--color-surface)',
      borderLeft: '1px solid var(--color-border)',
      boxShadow: 'var(--shadow-md)',
      zIndex: 100,
      display: 'flex',
      flexDirection: 'column',
      overflow: 'hidden',
    }}>
      {/* Header */}
      <div style={{
        padding: '12px 16px',
        borderBottom: '1px solid var(--color-border)',
        display: 'flex',
        alignItems: 'center',
        gap: 8,
        flexShrink: 0,
      }}>
        <Train size={18} style={{ color: 'var(--color-primary)' }} />
        <div style={{ flex: 1 }}>
          <div style={{ fontWeight: 700, fontSize: 15 }}>{trainNo}</div>
          {data && (
            <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
              {data.direction === 'DOWN' ? '하행' : '상행'}
              {data.end_time && ` | 운행종료 ${fmtTime(data.end_time)}`}
            </div>
          )}
        </div>
        <button
          className="btn-icon"
          onClick={onClose}
          style={{ padding: 4 }}
        >
          <X size={16} />
        </button>
      </div>

      {loading ? (
        <div style={{ padding: 32, textAlign: 'center' }}>
          <Loader2 size={18} className="spinner" />
        </div>
      ) : !data ? (
        <div style={{ padding: 32, textAlign: 'center', color: 'var(--color-text-muted)', fontSize: 13 }}>
          데이터를 불러올 수 없습니다
        </div>
      ) : (
        <div style={{ flex: 1, overflow: 'auto', padding: '12px 16px' }}>
          {/* Summary cards */}
          <div style={{
            display: 'grid', gridTemplateColumns: '1fr 1fr',
            gap: 8, marginBottom: 16,
          }}>
            <MiniCard label="정차" value={`${data.summary.total_stops}역`} icon={MapPin} />
            <MiniCard label="대기" value={`${data.summary.stay_count}회`} icon={Clock} />
            <MiniCard
              label="평균 지연"
              value={fmtDelay(data.summary.avg_delay_sec) || '0초'}
              icon={Clock}
              color={data.summary.avg_delay_sec > 180 ? 'var(--color-danger)' : undefined}
            />
            <MiniCard
              label="최대 지연"
              value={fmtDelay(data.summary.max_delay_sec) || '0초'}
              icon={AlertTriangle}
              color={data.summary.max_delay_sec > 300 ? 'var(--color-danger)' : undefined}
            />
          </div>

          {/* Station timeline */}
          <div style={{ marginBottom: 16 }}>
            <SectionLabel>역별 정차 기록</SectionLabel>
            {data.station_timeline.length === 0 ? (
              <p style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>정차 기록 없음</p>
            ) : (
              <div style={{ position: 'relative', paddingLeft: 16 }}>
                {/* Vertical line */}
                <div style={{
                  position: 'absolute', left: 6, top: 4, bottom: 4,
                  width: 2, background: 'var(--color-border)',
                }} />

                {data.station_timeline.map((st, i) => (
                  <div key={st.stn_cd} style={{ position: 'relative', marginBottom: 12 }}>
                    {/* Dot */}
                    <div style={{
                      position: 'absolute', left: -13, top: 4,
                      width: 8, height: 8, borderRadius: '50%',
                      background: st.actual_arrival ? 'var(--color-primary)' : 'var(--color-border)',
                      border: '2px solid var(--color-surface)',
                    }} />

                    <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 2 }}>
                      {st.stn_nm}
                    </div>

                    <div style={{ fontSize: 11, display: 'flex', flexDirection: 'column', gap: 1 }}>
                      {/* Arrival */}
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <span style={{ color: 'var(--color-text-muted)', width: 28 }}>도착</span>
                        <span className="mono" style={{ color: 'var(--color-text-secondary)' }}>
                          {fmtTime(st.planned_arrival) || '-'}
                        </span>
                        <span style={{ color: 'var(--color-text-muted)' }}>→</span>
                        <span className="mono" style={{ fontWeight: 500 }}>
                          {fmtTime(st.actual_arrival) || '-'}
                        </span>
                        {st.arrival_delay_sec !== undefined && (
                          <span className={`badge ${delayBadgeClass(st.arrival_delay_sec)}`} style={{ fontSize: 10 }}>
                            {fmtDelay(st.arrival_delay_sec)}
                          </span>
                        )}
                      </div>
                      {/* Departure */}
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <span style={{ color: 'var(--color-text-muted)', width: 28 }}>출발</span>
                        <span className="mono" style={{ color: 'var(--color-text-secondary)' }}>
                          {fmtTime(st.planned_departure) || '-'}
                        </span>
                        <span style={{ color: 'var(--color-text-muted)' }}>→</span>
                        <span className="mono" style={{ fontWeight: 500 }}>
                          {fmtTime(st.actual_departure) || '-'}
                        </span>
                        {st.departure_delay_sec !== undefined && (
                          <span className={`badge ${delayBadgeClass(st.departure_delay_sec)}`} style={{ fontSize: 10 }}>
                            {fmtDelay(st.departure_delay_sec)}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Incidents */}
          {data.incidents.length > 0 && (
            <div style={{ marginBottom: 16 }}>
              <SectionLabel>이례상황</SectionLabel>
              {data.incidents.map((inc, i) => (
                <div key={i} style={{
                  padding: '6px 8px', marginBottom: 4,
                  background: 'rgba(239, 68, 68, 0.08)', borderRadius: 'var(--radius-sm)',
                  fontSize: 11, display: 'flex', alignItems: 'center', gap: 6,
                }}>
                  <AlertTriangle size={12} style={{ color: 'var(--color-danger)', flexShrink: 0 }} />
                  <div>
                    <span className="mono" style={{ fontWeight: 500 }}>{fmtTime(inc.time)}</span>
                    {' '}
                    <span className={`badge ${inc.phase === 'START' ? 'badge-danger' : 'badge-success'}`}>
                      {inc.phase === 'START' ? '시작' : '종료'}
                    </span>
                    {inc.description && (
                      <span style={{ color: 'var(--color-text-secondary)', marginLeft: 4 }}>
                        {inc.description}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Key events */}
          <div>
            <SectionLabel>주요 이벤트 ({data.key_events.length}건)</SectionLabel>
            <div style={{ maxHeight: 300, overflow: 'auto' }}>
              {data.key_events.map((ev, i) => (
                <div key={i} style={{
                  display: 'flex', alignItems: 'center', gap: 6,
                  padding: '2px 0', fontSize: 11,
                  borderBottom: '1px solid var(--color-border-light)',
                }}>
                  <span className="mono" style={{ color: 'var(--color-text-muted)', width: 60, flexShrink: 0 }}>
                    {fmtTime(ev.time)}
                  </span>
                  <EventBadge type={ev.type} />
                  <span className="mono" style={{ color: 'var(--color-text-secondary)', fontSize: 10 }}>
                    {ev.lncr_nm || ''}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function MiniCard({ label, value, icon: Icon, color }) {
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 6,
      padding: '6px 8px', background: 'var(--color-bg)',
      borderRadius: 'var(--radius-sm)',
    }}>
      <Icon size={14} style={{ color: color || 'var(--color-primary)', flexShrink: 0 }} />
      <div>
        <div style={{ fontSize: 10, color: 'var(--color-text-muted)' }}>{label}</div>
        <div style={{ fontSize: 13, fontWeight: 600, fontFamily: 'var(--font-mono)', color }}>{value}</div>
      </div>
    </div>
  );
}

function SectionLabel({ children }) {
  return (
    <div style={{
      fontSize: 11, fontWeight: 700, color: 'var(--color-text-secondary)',
      textTransform: 'uppercase', letterSpacing: 0.5,
      marginBottom: 8, paddingBottom: 4,
      borderBottom: '1px solid var(--color-border)',
    }}>
      {children}
    </div>
  );
}

function EventBadge({ type }) {
  const colors = {
    STAY_START: 'badge-warning',
    STAY_END: 'badge-info',
    STATION_STOP: 'badge-info',
    STATION_DEPART: 'badge-success',
    TRAIN_END: 'badge-success',
  };
  return (
    <span className={`badge ${colors[type] || 'badge-neutral'}`} style={{ fontSize: 10, flexShrink: 0 }}>
      {TYPE_LABELS[type] || type}
    </span>
  );
}
