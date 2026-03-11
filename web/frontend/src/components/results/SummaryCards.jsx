import { BarChart3, Train, MapPin, AlertTriangle, Zap, Filter } from '../../utils/icons';
import useSimulationStore from '../../store/simulationStore';

const CARDS = [
  { key: 'total_trains', label: '운행 열차', icon: Train, color: 'var(--color-primary)' },
  { key: 'total_trains_completed', label: '완주 열차', icon: Train, color: 'var(--color-success)' },
  { key: 'total_stops', label: '정차 횟수', icon: MapPin, color: 'var(--color-info)' },
  { key: 'total_events', label: '총 이벤트', icon: Zap, color: 'var(--color-warning)' },
  { key: 'total_delay_alarms', label: '장시간 지연', icon: AlertTriangle, color: 'var(--color-danger)' },
];

export default function SummaryCards({ summary }) {
  const trainFilter = useSimulationStore((s) => s.simParams.trainFilter);
  if (!summary) return null;

  const filterActive = trainFilter !== null;

  return (
    <div style={{ marginBottom: 24 }}>
      {filterActive && (
        <div style={{
          display: 'flex', alignItems: 'center', gap: 8,
          marginBottom: 12, padding: '8px 12px',
          background: 'var(--color-primary-light)', borderRadius: 6,
          fontSize: 12, color: 'var(--color-primary)',
          border: '1px solid var(--color-primary-light)',
          fontWeight: 600,
        }}>
          <Filter size={14} />
          열차 필터 적용 중: {trainFilter.length}편 (통계는 전체 시뮬레이션 기준)
        </div>
      )}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(5, 1fr)',
        gap: 16,
      }}>
        {CARDS.map(({ key, label, icon: Icon, color }) => (
          <div 
            key={key} 
            style={{ 
              background: 'var(--sidebar-section-bg)',
              border: '1px solid var(--color-border)',
              borderRadius: 8,
              padding: '16px 20px',
              display: 'flex',
              flexDirection: 'column',
              gap: 12,
              transition: 'transform 0.2s, border-color 0.2s',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--color-text-secondary)' }}>{label}</div>
              <Icon size={16} style={{ color, opacity: 0.8 }} />
            </div>
            <div style={{ 
              fontSize: 24, 
              fontWeight: 800, 
              color: 'var(--color-text)',
              fontFamily: 'var(--font-mono)',
              letterSpacing: '-0.5px'
            }}>
              {(summary[key] ?? 0).toLocaleString()}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
