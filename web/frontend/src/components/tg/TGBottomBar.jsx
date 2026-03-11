import { useState, useEffect } from 'react';
import useSimulationStore from '../../store/simulationStore';
import useToastStore from '../../store/toastStore';
import TrainSelector from '../control/TrainSelector';
import EventLogTable from '../results/EventLogTable';
import TrainAnalysisPanel from './TrainAnalysisPanel';
import {
  Eye, EyeOff, Search, RefreshCw, Download,
  ChevronUp, ChevronDown, X,
} from '../../utils/icons';

function downloadSvgAsPng(svgRef) {
  const svg = svgRef?.current;
  if (!svg) {
    useToastStore.getState().addToast('SVG가 준비되지 않았습니다', 'error');
    return;
  }
  try {
    const serializer = new XMLSerializer();
    const svgStr = serializer.serializeToString(svg);
    const canvas = document.createElement('canvas');
    const rect = svg.getBoundingClientRect();
    const scale = 2;
    canvas.width = rect.width * scale;
    canvas.height = rect.height * scale;
    const ctx = canvas.getContext('2d');
    ctx.scale(scale, scale);
    const img = new Image();
    const blob = new Blob([svgStr], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    img.onload = () => {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, rect.width, rect.height);
      ctx.drawImage(img, 0, 0, rect.width, rect.height);
      URL.revokeObjectURL(url);
      const a = document.createElement('a');
      a.download = 'train_graph.png';
      a.href = canvas.toDataURL('image/png');
      a.click();
      useToastStore.getState().addToast('PNG 저장 완료', 'success');
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      useToastStore.getState().addToast('PNG 변환 실패', 'error');
    };
    img.src = url;
  } catch (e) {
    useToastStore.getState().addToast('PNG 저장 실패: ' + e.message, 'error');
  }
}

const TB = { fontSize: 12, display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' };

export default function TGBottomBar({ tgData, onResetZoom, onXZoom, svgRef }) {
  const tgFilters = useSimulationStore((s) => s.tgFilters);
  const setTGFilter = useSimulationStore((s) => s.setTGFilter);
  const simParams = useSimulationStore((s) => s.simParams);
  const setSimParam = useSimulationStore((s) => s.setSimParam);
  const schedules = useSimulationStore((s) => s.schedules);
  const fetchSchedules = useSimulationStore((s) => s.fetchSchedules);
  const currentSimId = useSimulationStore((s) => s.currentSimId);
  const selectedTrain = useSimulationStore((s) => s.selectedTrain);
  const setSelectedTrain = useSimulationStore((s) => s.setSelectedTrain);

  const [activeTab, setActiveTab] = useState('trains'); // null | 'trains' | 'events'

  // Auto-expand when a train is selected on the TG canvas
  useEffect(() => {
    if (selectedTrain) setActiveTab('trains');
  }, [selectedTrain]);

  useEffect(() => { fetchSchedules(); }, [fetchSchedules]);

  const downCount = tgData?.groups?.direction?.DOWN?.length || 0;
  const upCount = tgData?.groups?.direction?.UP?.length || 0;
  const filterCount = simParams.trainFilter ? simParams.trainFilter.length : (schedules?.length || 0);

  const toggleTab = (tab) => setActiveTab((prev) => prev === tab ? null : tab);

  return (
    <div style={{
      borderTop: '1px solid var(--color-border)',
      background: 'var(--color-surface)',
      flexShrink: 0,
    }}>
      {/* Toolbar row */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        padding: '5px 12px',
        gap: 6,
        fontSize: 12,
        flexWrap: 'wrap',
        borderBottom: activeTab ? '1px solid var(--color-border-light)' : 'none',
      }}>
        {/* Direction filters */}
        <label style={TB}>
          <input
            type="checkbox"
            checked={tgFilters.showDown}
            onChange={(e) => setTGFilter('showDown', e.target.checked)}
          />
          <span style={{ color: '#3b82f6' }}>하행 (AI)</span>
          <span style={{ color: 'var(--color-text-muted)', fontSize: 11 }}>{downCount}</span>
        </label>
        <label style={TB}>
          <input
            type="checkbox"
            checked={tgFilters.showDownPhysics}
            onChange={(e) => setTGFilter('showDownPhysics', e.target.checked)}
          />
          <span style={{ color: '#3b82f6', opacity: 0.7 }}>하행 (물리)</span>
        </label>
        
        <label style={TB}>
          <input
            type="checkbox"
            checked={tgFilters.showUp}
            onChange={(e) => setTGFilter('showUp', e.target.checked)}
          />
          <span style={{ color: '#ef4444' }}>상행 (AI)</span>
          <span style={{ color: 'var(--color-text-muted)', fontSize: 11 }}>{upCount}</span>
        </label>
        <label style={TB}>
          <input
            type="checkbox"
            checked={tgFilters.showUpPhysics}
            onChange={(e) => setTGFilter('showUpPhysics', e.target.checked)}
          />
          <span style={{ color: '#ef4444', opacity: 0.7 }}>상행 (물리)</span>
        </label>

        <span style={{ color: 'var(--color-border)', margin: '0 2px' }}>|</span>

        {/* Overlay toggles */}
        <label style={TB}>
          <input
            type="checkbox"
            checked={tgFilters.showSchedule}
            onChange={(e) => setTGFilter('showSchedule', e.target.checked)}
          />
          <span style={{ color: 'var(--color-success)' }}>스케줄</span>
        </label>
        <label style={TB}>
          <input
            type="checkbox"
            checked={tgFilters.showIncidents}
            onChange={(e) => setTGFilter('showIncidents', e.target.checked)}
          />
          {tgFilters.showIncidents ? <Eye size={12} /> : <EyeOff size={12} />}
          이례상황
        </label>
        <label style={TB}>
          <input
            type="checkbox"
            checked={tgFilters.showActual}
            onChange={(e) => setTGFilter('showActual', e.target.checked)}
          />
          <span style={{ color: '#8b5cf6' }}>실적</span>
        </label>

        <span style={{ color: 'var(--color-border)', margin: '0 2px' }}>|</span>

        {/* Train search */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 3 }}>
          <Search size={12} style={{ color: 'var(--color-text-muted)' }} />
          <input
            type="text"
            placeholder="열차 검색"
            value={tgFilters.searchQuery}
            onChange={(e) => setTGFilter('searchQuery', e.target.value)}
            style={{ width: 80, fontSize: 11, padding: '2px 4px' }}
          />
        </div>

        <span style={{ color: 'var(--color-border)', margin: '0 2px' }}>|</span>

        {/* Zoom controls */}
        <button className="btn btn-sm" style={{ padding: '2px 6px', fontSize: 11 }}
          onClick={() => onXZoom?.(1.5)} title="시간축 확대">X+</button>
        <button className="btn btn-sm" style={{ padding: '2px 6px', fontSize: 11 }}
          onClick={() => onXZoom?.(1 / 1.5)} title="시간축 축소">X−</button>
        <button className="btn btn-sm" style={{ padding: '2px 6px', fontSize: 11 }}
          onClick={onResetZoom}><RefreshCw size={11} /></button>

        <button className="btn btn-sm" style={{ padding: '2px 6px', fontSize: 11 }}
          onClick={() => downloadSvgAsPng(svgRef)}><Download size={11} /> PNG</button>

        {/* Spacer */}
        <div style={{ flex: 1 }} />

        {/* Tab buttons */}
        <button
          onClick={() => toggleTab('trains')}
          style={{
            padding: '3px 8px', fontSize: 11, fontWeight: 500,
            border: 'none', borderRadius: 'var(--radius-sm)', cursor: 'pointer',
            background: activeTab === 'trains' ? 'var(--color-primary-light)' : 'transparent',
            color: activeTab === 'trains' ? 'var(--color-primary)' : 'var(--color-text-secondary)',
          }}
        >
          열차 선택 ({filterCount})
        </button>
        <button
          onClick={() => toggleTab('events')}
          style={{
            padding: '3px 8px', fontSize: 11, fontWeight: 500,
            border: 'none', borderRadius: 'var(--radius-sm)', cursor: 'pointer',
            background: activeTab === 'events' ? 'var(--color-primary-light)' : 'transparent',
            color: activeTab === 'events' ? 'var(--color-primary)' : 'var(--color-text-secondary)',
          }}
        >
          이벤트 로그
        </button>
        <button
          className="btn-icon"
          onClick={() => setActiveTab(null)}
          style={{ padding: 2, opacity: activeTab ? 1 : 0.3 }}
          title={activeTab ? '접기' : '펼치기'}
        >
          {activeTab ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
        </button>
      </div>

      {/* Content area */}
      {activeTab === 'trains' && schedules && (
        <div style={{
          display: 'flex',
          height: selectedTrain ? 260 : undefined,
          maxHeight: selectedTrain ? undefined : 250,
          overflow: 'hidden',
        }}>
          {/* Left: TrainAnalysisPanel (only when a train is selected) */}
          {selectedTrain && (
            <div style={{ flex: '0 0 50%', overflow: 'hidden', position: 'relative' }}>
              <button
                className="btn-icon"
                onClick={() => setSelectedTrain(null)}
                title="분석 닫기"
                style={{
                  position: 'absolute', top: 4, right: 8, zIndex: 2,
                  color: 'var(--color-text-muted)',
                }}
              >
                <X size={14} />
              </button>
              <TrainAnalysisPanel tgData={tgData} trainNo={selectedTrain} />
            </div>
          )}

          {/* Right (or full): TrainSelector */}
          <div style={{
            flex: selectedTrain ? '0 0 50%' : '1 1 auto',
            overflow: 'auto',
            padding: '0 12px 8px',
            borderLeft: selectedTrain ? '1px solid var(--color-border-light)' : 'none',
          }}>
            <TrainSelector
              schedules={schedules}
              selected={simParams.trainFilter}
              onChange={(val) => setSimParam('trainFilter', val)}
              onClose={() => setActiveTab(null)}
            />
          </div>
        </div>
      )}

      {activeTab === 'events' && currentSimId && (
        <div style={{ maxHeight: 280, overflow: 'auto', padding: '0 12px 8px' }}>
          <EventLogTable simId={currentSimId} />
        </div>
      )}
    </div>
  );
}
