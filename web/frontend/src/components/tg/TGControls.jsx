import { useState } from 'react';
import useSimulationStore from '../../store/simulationStore';
import useToastStore from '../../store/toastStore';
import { Filter, Search, RefreshCw, Eye, EyeOff, ChevronDown, ChevronRight, Download } from '../../utils/icons';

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
    const scale = 2; // retina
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

export default function TGControls({ tgData, onResetZoom, onXZoom, svgRef }) {
  const tgFilters = useSimulationStore((s) => s.tgFilters);
  const setTGFilter = useSimulationStore((s) => s.setTGFilter);
  const [open, setOpen] = useState(false);

  const downCount = tgData?.groups?.direction?.DOWN?.length || 0;
  const upCount = tgData?.groups?.direction?.UP?.length || 0;

  return (
    <div style={{
      background: 'var(--color-surface)',
      border: '1px solid var(--color-border)',
      borderRadius: 'var(--radius-md)',
      boxShadow: 'var(--shadow-md)',
      minWidth: 180,
    }}>
      {/* Toggle header */}
      <button
        onClick={() => setOpen(!open)}
        style={{
          display: 'flex', alignItems: 'center', gap: 6,
          width: '100%', padding: '6px 10px',
          border: 'none', background: 'transparent',
          cursor: 'pointer', fontSize: 12, fontWeight: 600,
        }}
      >
        <Filter size={13} />
        필터
        {open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
      </button>

      {open && (
        <div style={{ padding: '4px 10px 10px' }}>
          {/* Direction */}
          <div style={{ marginBottom: 8 }}>
            <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', marginBottom: 4 }}>방향</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)', gap: 8 }}>
              <div>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, cursor: 'pointer', marginBottom: 4 }}>
                  <input
                    type="checkbox"
                    checked={tgFilters.showDown}
                    onChange={(e) => setTGFilter('showDown', e.target.checked)}
                  />
                  <span style={{ color: '#3b82f6' }}>하행 (AI)</span>
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={tgFilters.showDownPhysics}
                    onChange={(e) => setTGFilter('showDownPhysics', e.target.checked)}
                  />
                  <span style={{ color: '#3b82f6', opacity: 0.8 }}>하행 (물리)</span>
                </label>
              </div>
              <div>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, cursor: 'pointer', marginBottom: 4 }}>
                  <input
                    type="checkbox"
                    checked={tgFilters.showUp}
                    onChange={(e) => setTGFilter('showUp', e.target.checked)}
                  />
                  <span style={{ color: '#ef4444' }}>상행 (AI)</span>
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={tgFilters.showUpPhysics}
                    onChange={(e) => setTGFilter('showUpPhysics', e.target.checked)}
                  />
                  <span style={{ color: '#ef4444', opacity: 0.8 }}>상행 (물리)</span>
                </label>
              </div>
            </div>
            <div style={{ color: 'var(--color-text-muted)', fontSize: 10, marginTop: 4, textAlign: 'right' }}>
              DOWN: {downCount}편 / UP: {upCount}편
            </div>
          </div>

          {/* Schedule toggle */}
          <div style={{ marginBottom: 8 }}>
            <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', marginBottom: 4 }}>오버레이</div>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, cursor: 'pointer', marginBottom: 2 }}>
              <input
                type="checkbox"
                checked={tgFilters.showSchedule}
                onChange={(e) => setTGFilter('showSchedule', e.target.checked)}
              />
              <span style={{ color: 'var(--color-success)' }}>스케줄</span>
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, cursor: 'pointer', marginBottom: 2 }}>
              <input
                type="checkbox"
                checked={tgFilters.showIncidents}
                onChange={(e) => setTGFilter('showIncidents', e.target.checked)}
              />
              {tgFilters.showIncidents ? <Eye size={12} /> : <EyeOff size={12} />}
              이례상황
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={tgFilters.showActual}
                onChange={(e) => setTGFilter('showActual', e.target.checked)}
              />
              <span style={{ color: '#8b5cf6' }}>실적</span>
            </label>
          </div>

          {/* Train search */}
          <div style={{ marginBottom: 8 }}>
            <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', marginBottom: 4 }}>열차 검색</div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              <Search size={12} style={{ color: 'var(--color-text-muted)' }} />
              <input
                type="text"
                placeholder="예: A0001"
                value={tgFilters.searchQuery}
                onChange={(e) => setTGFilter('searchQuery', e.target.value)}
                style={{ flex: 1, fontSize: 12, padding: '3px 6px' }}
              />
            </div>
          </div>

          {/* Zoom controls */}
          <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', marginBottom: 4, marginTop: 4 }}>줌</div>
          <div style={{ display: 'flex', gap: 4, marginBottom: 4 }}>
            <button
              className="btn btn-sm"
              style={{ flex: 1, justifyContent: 'center', fontSize: 11 }}
              onClick={() => onXZoom?.(1.5)}
              title="시간축 확대"
            >
              X +
            </button>
            <button
              className="btn btn-sm"
              style={{ flex: 1, justifyContent: 'center', fontSize: 11 }}
              onClick={() => onXZoom?.(1 / 1.5)}
              title="시간축 축소"
            >
              X −
            </button>
          </div>
          <button
            className="btn btn-sm"
            style={{ width: '100%', justifyContent: 'center', marginBottom: 4 }}
            onClick={onResetZoom}
          >
            <RefreshCw size={12} /> 줌 리셋
          </button>

          {/* PNG download */}
          <button
            className="btn btn-sm"
            style={{ width: '100%', justifyContent: 'center' }}
            onClick={() => downloadSvgAsPng(svgRef)}
          >
            <Download size={12} /> PNG 저장
          </button>
        </div>
      )}
    </div>
  );
}
