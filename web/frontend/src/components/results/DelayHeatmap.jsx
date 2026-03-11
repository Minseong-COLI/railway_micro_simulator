import { useEffect, useState } from 'react';
import { fetchJSON } from '../../api/client';
import { Loader2 } from '../../utils/icons';

const DELAY_COLORS = [
  { max: 0, bg: '#dcfce7', text: '#166534' },     // on time (green)
  { max: 60, bg: '#fef9c3', text: '#854d0e' },     // <1min (light yellow)
  { max: 180, bg: '#fed7aa', text: '#9a3412' },    // <3min (orange)
  { max: 300, bg: '#fecaca', text: '#991b1b' },    // <5min (light red)
  { max: 600, bg: '#f87171', text: '#fff' },        // <10min (red)
  { max: Infinity, bg: '#991b1b', text: '#fff' },   // 10min+ (dark red)
];

function delayColor(sec) {
  if (sec === null || sec === undefined) return { bg: 'var(--color-surface-hover)', text: 'var(--color-text-muted)' };
  if (sec < 0) return { bg: 'var(--color-primary-light)', text: 'var(--color-primary)' }; // early (blue)
  for (const c of DELAY_COLORS) {
    if (sec <= c.max) return c;
  }
  return DELAY_COLORS[DELAY_COLORS.length - 1];
}

function fmtDelay(sec) {
  if (sec === null || sec === undefined) return '-';
  const sign = sec < 0 ? '-' : '+';
  const abs = Math.abs(sec);
  if (abs < 60) return `${sign}${abs}s`;
  const m = Math.floor(abs / 60);
  const s = abs % 60;
  return s > 0 ? `${sign}${m}m${s}s` : `${sign}${m}m`;
}

export default function DelayHeatmap({ simId, onTrainClick }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [hoveredCell, setHoveredCell] = useState(null);

  useEffect(() => {
    if (!simId) return;
    setLoading(true);
    fetchJSON(`/simulations/${simId}/results/delay_heatmap`)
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

  if (!data || !data.trains || data.trains.length === 0) {
    return (
      <div style={{ padding: 24, textAlign: 'center', color: 'var(--color-text-muted)', fontSize: 13 }}>
        지연 데이터 없음
      </div>
    );
  }

  const { stations, trains } = data;
  const downTrains = trains.filter((t) => t.direction === 'DOWN');
  const upTrains = trains.filter((t) => t.direction === 'UP');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      {/* Legend */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 10, flexShrink: 0, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 11, color: 'var(--color-text-secondary)', fontWeight: 600 }}>지연 범위:</span>
        {[
          { label: '조기', bg: 'var(--color-primary-light)', text: 'var(--color-primary)' },
          { label: '정시', bg: '#dcfce7', text: '#166534' },
          { label: '<1분', bg: '#fef9c3', text: '#854d0e' },
          { label: '<3분', bg: '#fed7aa', text: '#9a3412' },
          { label: '<5분', bg: '#fecaca', text: '#991b1b' },
          { label: '<10분', bg: '#f87171', text: '#fff' },
          { label: '10분+', bg: '#991b1b', text: '#fff' },
        ].map((item) => (
          <span
            key={item.label}
            style={{
              display: 'inline-flex', alignItems: 'center', gap: 3, fontSize: 10,
            }}
          >
            <span style={{
              width: 14, height: 14, borderRadius: 2,
              background: item.bg, border: '1px solid rgba(0,0,0,0.1)',
            }} />
            {item.label}
          </span>
        ))}
        <span style={{ fontSize: 10, color: 'var(--color-text-muted)' }}>
          (스케줄 대비 실제 도착 시각 차이)
        </span>
      </div>

      {/* Tooltip */}
      {hoveredCell && (
        <div style={{
          position: 'fixed',
          left: hoveredCell.x + 12,
          top: hoveredCell.y - 10,
          background: 'var(--color-surface)',
          color: 'var(--color-text)',
          padding: '6px 10px',
          borderRadius: 6,
          fontSize: 11,
          zIndex: 1000,
          pointerEvents: 'none',
          whiteSpace: 'pre-line',
          lineHeight: 1.5,
          boxShadow: 'var(--shadow-md)',
        }}>
          {hoveredCell.text}
        </div>
      )}

      {/* Heatmap table */}
      <div style={{ flex: 1, overflow: 'auto', minHeight: 0 }}>
        <table style={{ borderCollapse: 'collapse', width: 'auto', minWidth: '100%' }}>
          <thead>
            <tr>
              <StickyTh style={{ minWidth: 80 }}>열차</StickyTh>
              <StickyTh style={{ minWidth: 40 }}>방향</StickyTh>
              {stations.map((s) => (
                <StickyTh key={s.stn_cd} style={{ minWidth: 80, textAlign: 'center' }}>
                  {s.stn_nm}
                </StickyTh>
              ))}
            </tr>
          </thead>
          <tbody>
            {downTrains.length > 0 && (
              <tr>
                <td colSpan={stations.length + 2} style={{
                  padding: '4px 8px', fontSize: 10, fontWeight: 700,
                  background: 'var(--color-bg)', color: 'var(--color-text-secondary)',
                  borderBottom: '1px solid var(--color-border)',
                }}>
                  DOWN ({downTrains.length}편)
                </td>
              </tr>
            )}
            {downTrains.map((train) => (
              <HeatmapRow
                key={train.trn_no}
                train={train}
                stations={stations}
                onHover={setHoveredCell}
                onTrainClick={onTrainClick}
              />
            ))}
            {upTrains.length > 0 && (
              <tr>
                <td colSpan={stations.length + 2} style={{
                  padding: '4px 8px', fontSize: 10, fontWeight: 700,
                  background: 'var(--color-bg)', color: 'var(--color-text-secondary)',
                  borderBottom: '1px solid var(--color-border)',
                }}>
                  UP ({upTrains.length}편)
                </td>
              </tr>
            )}
            {upTrains.map((train) => (
              <HeatmapRow
                key={train.trn_no}
                train={train}
                stations={stations}
                onHover={setHoveredCell}
                onTrainClick={onTrainClick}
              />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function HeatmapRow({ train, stations, onHover, onTrainClick }) {
  const delayMap = {};
  for (const d of train.delays) {
    delayMap[d.stn_cd] = d;
  }

  return (
    <tr>
      <td style={tdMono}>
        <button
          onClick={() => onTrainClick?.(train.trn_no)}
          style={{
            background: 'none', border: 'none', cursor: 'pointer',
            color: 'var(--color-primary)', fontFamily: 'var(--font-mono)',
            fontSize: 12, fontWeight: 500, padding: 0,
            textDecoration: 'underline',
          }}
        >
          {train.trn_no}
        </button>
      </td>
      <td style={{ ...tdStyle, fontSize: 10 }}>
        <span className={`badge ${train.direction === 'DOWN' ? 'badge-info' : 'badge-warning'}`}>
          {train.direction === 'DOWN' ? '하행' : '상행'}
        </span>
      </td>
      {stations.map((stn) => {
        const d = delayMap[stn.stn_cd];
        const sec = d?.delay_seconds;
        const color = delayColor(sec);
        const tooltipText = d && sec !== null && sec !== undefined
          ? `${train.trn_no} → ${stn.stn_nm}\n계획: ${fmtTime(d.planned)}\n실제: ${fmtTime(d.actual)}\n지연: ${fmtDelay(sec)}`
          : `${train.trn_no} → ${stn.stn_nm}\n통과 (정차 없음)`;

        return (
          <td
            key={stn.stn_cd}
            style={{
              padding: '2px 4px',
              textAlign: 'center',
              fontSize: 11,
              fontFamily: 'var(--font-mono)',
              fontWeight: 500,
              background: color.bg,
              color: color.text,
              borderBottom: '1px solid rgba(0,0,0,0.06)',
              borderRight: '1px solid rgba(0,0,0,0.06)',
              cursor: 'default',
              transition: 'opacity 0.1s',
            }}
            onMouseEnter={(e) => onHover({
              x: e.clientX,
              y: e.clientY,
              text: tooltipText,
            })}
            onMouseMove={(e) => onHover({
              x: e.clientX,
              y: e.clientY,
              text: tooltipText,
            })}
            onMouseLeave={() => onHover(null)}
          >
            {fmtDelay(sec)}
          </td>
        );
      })}
    </tr>
  );
}

function fmtTime(iso) {
  if (!iso) return '';
  return iso.replace(/.*T/, '').replace(/\.\d+$/, '');
}

function StickyTh({ children, style }) {
  return (
    <th style={{
      textAlign: 'left', padding: '6px 8px', fontSize: 11,
      fontWeight: 600, color: 'var(--color-text-secondary)',
      borderBottom: '2px solid var(--color-border)',
      position: 'sticky', top: 0, background: 'var(--color-surface)',
      zIndex: 1,
      ...style,
    }}>
      {children}
    </th>
  );
}

const tdStyle = { padding: '3px 8px', fontSize: 12, borderBottom: '1px solid var(--color-border-light)' };
const tdMono = { ...tdStyle, fontFamily: 'var(--font-mono)' };
