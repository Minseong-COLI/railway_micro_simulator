import { useState } from 'react';
import useSimulationStore from '../../store/simulationStore';
import useTGData from '../../hooks/useTGData';
import useLSData from '../../hooks/useLSData';
import LSCanvas from './LSCanvas';
import TimeSlider from './TimeSlider';
import LSInfoPanel from './LSInfoPanel';
import { Loader2 } from '../../utils/icons';

export default function LineSchematic() {
  const currentSimId = useSimulationStore((s) => s.currentSimId);
  const simStatus = useSimulationStore((s) => s.simStatus);
  const tgData = useSimulationStore((s) => s.tgData);
  // Ensure TG data is loaded (for time range)
  useTGData();

  const { trackLayout, stateAt, currentTime, setCurrentTime, timeRange, loading, fetchStateImmediate } = useLSData();
  const [selectedTrain, setSelectedTrain] = useState(null);

  if (!currentSimId) {
    return (
      <div style={{ ...containerStyle, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <span style={{ color: 'var(--color-text-muted)' }}>시뮬레이션을 실행하세요</span>
      </div>
    );
  }

  if (simStatus === 'running') {
    return (
      <div style={{ ...containerStyle, display: 'flex', alignItems: 'center', justifyContent: 'center', flexDirection: 'column', gap: 8 }}>
        <Loader2 size={24} className="spinner" style={{ color: 'var(--color-primary)' }} />
        <span style={{ color: 'var(--color-text-secondary)' }}>시뮬레이션 실행 중...</span>
      </div>
    );
  }

  if (!trackLayout) {
    return (
      <div style={{ ...containerStyle, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <Loader2 size={24} className="spinner" style={{ color: 'var(--color-text-muted)' }} />
      </div>
    );
  }

  return (
    <div style={containerStyle}>
      {/* SVG area */}
      <div style={{ flex: 1, position: 'relative', overflow: 'hidden' }}>
        <LSCanvas
          trackLayout={trackLayout}
          stateAt={stateAt}
          selectedTrain={selectedTrain}
          onSelectTrain={setSelectedTrain}
        />

        {/* Loading indicator */}
        {loading && (
          <div style={{
            position: 'absolute', top: 8, right: 8,
            background: 'var(--color-surface)', borderRadius: 4, padding: '4px 8px',
            border: '1px solid var(--color-border)',
            display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, color: 'var(--color-text-secondary)',
          }}>
            <Loader2 size={12} className="spinner" /> 로딩...
          </div>
        )}

        {/* Legend */}
        {stateAt && (
          <div style={{
            position: 'absolute', top: 8, right: 8,
            background: 'var(--color-surface)', borderRadius: 6,
            border: '1px solid var(--color-border)',
            padding: '6px 10px', fontSize: 10, color: 'var(--color-text-secondary)',
            display: 'flex', gap: 12, alignItems: 'center', zIndex: 5,
          }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: '#3b82f6', display: 'inline-block' }} />
              운행(하행)
            </span>
            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: '#ef4444', display: 'inline-block' }} />
              운행(상행)
            </span>
            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              <span style={{ width: 10, height: 10, borderRadius: 2, background: 'rgba(250,204,21,0.15)', border: '2px solid #facc15', display: 'inline-block', boxSizing: 'border-box' }} />
              정차
            </span>
            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              <span style={{ width: 10, height: 10, transform: 'rotate(45deg)', background: 'rgba(249,115,22,0.15)', border: '2px solid #f97316', display: 'inline-block', boxSizing: 'border-box' }} />
              대기(STAY)
            </span>
          </div>
        )}

        {/* Info panel */}
        {selectedTrain && stateAt && (
          <LSInfoPanel
            trainNo={selectedTrain}
            stateAt={stateAt}
            onClose={() => setSelectedTrain(null)}
          />
        )}
      </div>

      {/* Stats bar */}
      {stateAt?.stats && <StatsBar stateAt={stateAt} />}

      {/* Time slider */}
      {timeRange && (
        <TimeSlider
          currentTime={currentTime}
          timeRange={timeRange}
          onChange={setCurrentTime}
          onImmediateChange={fetchStateImmediate}
          incidents={tgData?.incidents || []}
        />
      )}
    </div>
  );
}

function StatsBar({ stateAt }) {
  const { stats, faulted_tcs = [], speed_restricted_tcs = [], occupied_tcs = {} } = stateAt;
  const time = stateAt.time || '';
  const timeStr = time ? (time.match(/T([\d:]+)/) || [])[1]?.replace(/\.\d+$/, '') || '' : '';

  return (
    <div style={{
      background: 'var(--color-surface)',
      borderTop: '1px solid var(--color-border)',
      padding: '6px 16px',
      display: 'flex',
      alignItems: 'center',
      gap: 20,
      fontSize: 12,
      fontFamily: "'SF Mono', 'Consolas', monospace",
      color: 'var(--color-text-secondary)',
      flexShrink: 0,
    }}>
      <span>운행 <b style={{ color: '#3b82f6' }}>{stats.running}</b></span>
      <span>정차 <b style={{ color: '#facc15' }}>{stats.stopped || 0}</b></span>
      {(stats.stay || 0) > 0 && (
        <span>대기(STAY) <b style={{ color: '#f97316' }}>{stats.stay}</b></span>
      )}
      <span>미출발 <b style={{ color: 'var(--color-text-secondary)' }}>{stats.waiting}</b></span>
      <span>완료 <b style={{ color: '#22c55e' }}>{stats.completed}</b></span>
      <span>점유 <b style={{ color: 'var(--color-text)' }}>{Object.keys(occupied_tcs).length}</b></span>
      {faulted_tcs.length > 0 && (
        <span style={{ color: '#fbbf24' }}>장애 <b>{faulted_tcs.length}</b></span>
      )}
      {speed_restricted_tcs.length > 0 && (
        <span style={{ color: '#f97316' }}>서행 <b>{speed_restricted_tcs.length}</b></span>
      )}
    </div>
  );
}

const containerStyle = {
  height: '100%',
  display: 'flex',
  flexDirection: 'column',
  background: 'var(--color-bg)',
  color: 'var(--color-text)',
  fontFamily: "'SF Mono', 'D2Coding', 'Consolas', monospace",
};
