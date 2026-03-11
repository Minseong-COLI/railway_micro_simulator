import { useState, useRef, useMemo } from 'react';
import useSimulationStore from '../../store/simulationStore';
import useTGData from '../../hooks/useTGData';
import TGCanvas from './TGCanvas';
import TGBottomBar from './TGBottomBar';
import TGTooltip from './TGTooltip';
import TrainDetailPanel from './TrainDetailPanel';
import StreamingTGCanvas from './StreamingTGCanvas';
import { Loader2 } from '../../utils/icons';

export default function TrainGraph() {
  const { tgData, loading } = useTGData();
  const selectedTrain = useSimulationStore((s) => s.selectedTrain);
  const setSelectedTrain = useSimulationStore((s) => s.setSelectedTrain);
  const simStatus = useSimulationStore((s) => s.simStatus);
  const currentSimId = useSimulationStore((s) => s.currentSimId);
  const streamingTG = useSimulationStore((s) => s.streamingTG);
  const simProgress = useSimulationStore((s) => s.simProgress);

  const [tooltip, setTooltip] = useState(null);
  const resetZoomRef = useRef(null);
  const xZoomRef = useRef(null);
  const svgRef = useRef(null);

  // Show streaming view during simulation
  const isStreaming = simStatus === 'running' && streamingTG;

  if (!currentSimId && !isStreaming) {
    return (
      <div style={{ padding: 32, color: 'var(--color-text-muted)', textAlign: 'center' }}>
        시뮬레이션을 실행하세요
      </div>
    );
  }

  if (isStreaming) {
    return (
      <div style={{ height: '100%', position: 'relative' }}>
        <StreamingTGCanvas streamingTG={streamingTG} />
        {simProgress && (
          <div style={{
            position: 'absolute', bottom: 8, left: 8,
            background: 'var(--color-surface)', color: 'var(--color-text)',
            padding: '4px 10px', borderRadius: 4, fontSize: 11,
            border: '1px solid var(--color-border)',
            boxShadow: 'var(--shadow-sm)',
          }}>
            {simProgress.processed.toLocaleString()} events | {simProgress.sim_time || ''}
          </div>
        )}
      </div>
    );
  }

  if (simStatus === 'running') {
    return (
      <div style={{ padding: 32, textAlign: 'center', color: 'var(--color-primary)' }}>
        <Loader2 size={24} className="spinner" style={{ marginBottom: 8 }} />
        <div>시뮬레이션 실행 중...</div>
      </div>
    );
  }

  if (loading) {
    return (
      <div style={{ padding: 32, textAlign: 'center', color: 'var(--color-text-muted)' }}>
        <Loader2 size={24} className="spinner" style={{ marginBottom: 8 }} />
        <div>TG 데이터 로딩 중...</div>
      </div>
    );
  }

  if (!tgData) {
    return (
      <div style={{ padding: 32, color: 'var(--color-text-muted)', textAlign: 'center' }}>
        TG 데이터 없음
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
      <div style={{ flex: 1, position: 'relative', overflow: 'hidden' }}>
        <TGCanvas
          tgData={tgData}
          selectedTrain={selectedTrain}
          onSelectTrain={setSelectedTrain}
          onHover={setTooltip}
          resetZoomRef={resetZoomRef}
          xZoomRef={xZoomRef}
          svgRef={svgRef}
        />
        {tooltip && <TGTooltip tooltip={tooltip} />}

        {/* Floating detail panel */}
        {selectedTrain && (
          <TrainDetailPanel
            tgData={tgData}
            trainNo={selectedTrain}
            onClose={() => setSelectedTrain(null)}
          />
        )}
      </div>

      {/* Bottom toolbar + panels */}
      <TGBottomBar
        tgData={tgData}
        onResetZoom={() => resetZoomRef.current?.()}
        onXZoom={(factor) => xZoomRef.current?.(factor)}
        svgRef={svgRef}
      />
    </div>
  );
}
