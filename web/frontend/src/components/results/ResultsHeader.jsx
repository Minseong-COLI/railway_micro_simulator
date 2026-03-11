import { Activity, Zap, Train, MapPin, AlertTriangle } from '../../utils/icons';

export default function ResultsHeader({ summary, simId, simStatus }) {
  if (!summary) return null;

  const model = (summary.params?.model || 'LSTM').toUpperCase();
  const dateStr = summary.params?.date || '-';
  const completed = summary.total_trains_completed || 0;
  const total = summary.total_trains || 0;
  
  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      gap: 20,
      padding: '10px 20px',
      background: 'var(--sidebar-bg)',
      borderBottom: '1px solid var(--color-border)',
      color: 'var(--color-text)',
      flexShrink: 0,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, paddingRight: 12, borderRight: '1px solid var(--color-border)' }}>
        <div style={{
          display: 'flex', alignItems: 'center', gap: 6,
          background: 'var(--color-primary-light)',
          color: 'var(--color-primary)',
          padding: '4px 10px',
          borderRadius: 9999,
          fontSize: 12,
          fontWeight: 700,
        }}>
          <Activity size={14} /> 완료
        </div>
        <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--color-text)', marginLeft: 4 }}>{model}</div>
        <div style={{ fontSize: 13, color: 'var(--color-text-muted)' }}>|</div>
        <div style={{ fontSize: 13, color: 'var(--color-text-muted)' }}>{dateStr}</div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: 24, flex: 1 }}>
        <StatItem icon={Train} label="완주" value={`${completed}/${total}`} />
        <StatItem icon={MapPin} label="정차" value={summary.total_stops} />
        <StatItem icon={Zap} label="전체" value={summary.total_events} />
        <StatItem icon={AlertTriangle} label="이벤트" value={summary.total_incidents || (summary.incidents?.length || 0)} />
      </div>

      <div style={{ fontSize: 11, color: 'var(--color-text-muted)', fontWeight: 700, letterSpacing: '0.5px' }}>
        {simId?.slice(0, 8).toUpperCase()}
      </div>
    </div>
  );
}

function StatItem({ icon: Icon, label, value }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <div style={{ color: 'var(--color-text-secondary)', fontSize: 11, fontWeight: 600 }}>{label}</div>
      <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--color-text)' }}>{value.toLocaleString()}</div>
    </div>
  );
}
