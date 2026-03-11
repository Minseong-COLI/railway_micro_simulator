import { formatTime } from '../../utils/time';
import { INCIDENT_COLORS } from '../../utils/color';
import useThemeColors from '../../hooks/useThemeColors';

export default function TGTooltip({ tooltip }) {
  const tc = useThemeColors();

  if (!tooltip) return null;

  // Incident tooltip
  if (tooltip.isIncident) {
    const color = INCIDENT_COLORS[tooltip.type] || '#f59e0b';
    return (
      <div
        style={{
          position: 'absolute',
          left: tooltip.x + 12,
          top: tooltip.y - 10,
          background: tc.tooltipBg,
          color: tc.tooltipText,
          padding: '8px 12px',
          borderRadius: 6,
          fontSize: 12,
          lineHeight: 1.6,
          pointerEvents: 'none',
          zIndex: 20,
          whiteSpace: 'nowrap',
          boxShadow: `0 2px 8px ${tc.shadow}`,
          borderLeft: `3px solid ${color}`,
          border: `1px solid ${tc.tooltipBorder}`,
          maxWidth: 320,
        }}
      >
        <div style={{ fontWeight: 600, marginBottom: 2, color }}>
          {tooltip.label}
        </div>
        {tooltip.target_train && (
          <div style={{ fontSize: 11 }}>대상 열차: {tooltip.target_train}</div>
        )}
        {tooltip.target_tc && (
          <div style={{ fontSize: 11 }}>대상 궤도: {tooltip.target_tc}</div>
        )}
        {tooltip.target_tcs && tooltip.target_tcs.length > 0 && (
          <div style={{ fontSize: 11, whiteSpace: 'normal' }}>
            대상 궤도: {tooltip.target_tcs.join(', ')}
          </div>
        )}
        <div className="mono" style={{ fontSize: 11, opacity: 0.8 }}>
          {formatTime(tooltip.trigger_time)} ~ {formatTime(tooltip.end_time)}
        </div>
        {tooltip.description && (
          <div style={{ fontSize: 11, opacity: 0.7, marginTop: 2, whiteSpace: 'normal' }}>
            {tooltip.description}
          </div>
        )}
      </div>
    );
  }

  // Train point tooltip
  return (
    <div
      style={{
        position: 'absolute',
        left: tooltip.x + 12,
        top: tooltip.y - 10,
        background: tc.tooltipBg,
        color: tc.tooltipText,
        padding: '6px 10px',
        borderRadius: 6,
        fontSize: 12,
        lineHeight: 1.6,
        pointerEvents: 'none',
        zIndex: 20,
        whiteSpace: 'nowrap',
        boxShadow: `0 2px 8px ${tc.shadow}`,
        border: `1px solid ${tc.tooltipBorder}`,
      }}
    >
      <div style={{ fontWeight: 600, marginBottom: 2 }}>
        {tooltip.trn}{' '}
        <span style={{ fontWeight: 400, opacity: 0.7 }}>
          ({tooltip.direction === 'DOWN' ? '하행' : '상행'})
        </span>
      </div>
      <div className="mono" style={{ fontSize: 11 }}>
        시각: {formatTime(tooltip.time)}
      </div>
      <div className="mono" style={{ fontSize: 11 }}>
        위치: {tooltip.distance_km} km
      </div>
      {tooltip.lncr_nm && (
        <div className="mono" style={{ fontSize: 11, opacity: 0.7 }}>
          궤도: {tooltip.lncr_nm}
        </div>
      )}
    </div>
  );
}
