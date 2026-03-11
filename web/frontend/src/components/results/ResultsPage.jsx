import { useState, useEffect } from 'react';
import { fetchJSON } from '../../api/client';
import useSimulationStore from '../../store/simulationStore';
import SummaryCards from './SummaryCards';
import ResultsHeader from './ResultsHeader';
import StopRecordsTable, { DelayAlarmsTable } from './StopRecordsTable';
import EventLogTable from './EventLogTable';
import IncidentLogTable from './IncidentLogTable';
import DelayHeatmap from './DelayHeatmap';
import DelayPropagation from './DelayPropagation';
import TrainDetailPanel from './TrainDetailPanel';
import { Loader2, Download } from '../../utils/icons';
import { downloadCSV } from '../../utils/csv';
import useToastStore from '../../store/toastStore';

const CSV_ENDPOINTS = {
  stop_records: { path: 'stop_records', file: 'stop_records.csv' },
  delay_alarms: { path: 'delay_alarms', file: 'delay_alarms.csv' },
  event_log: { path: 'event_log?limit=100000', file: 'event_log.csv', key: 'events' },
  incident_log: { path: 'incident_log', file: 'incident_log.csv' },
};

async function handleCSVDownload(simId, tab) {
  const cfg = CSV_ENDPOINTS[tab];
  if (!cfg) return;
  try {
    const data = await fetchJSON(`/simulations/${simId}/results/${cfg.path}`);
    const rows = cfg.key ? data[cfg.key] : data;
    if (!rows || rows.length === 0) {
      useToastStore.getState().addToast('다운로드할 데이터가 없습니다', 'info');
      return;
    }
    downloadCSV(rows, cfg.file);
    useToastStore.getState().addToast(`${cfg.file} 다운로드 완료`, 'success');
  } catch (e) {
    useToastStore.getState().addToast('CSV 다운로드 실패: ' + (e.message || e), 'error');
  }
}

const TABS = [
  { id: 'delay_heatmap', label: '지연 히트맵' },
  { id: 'delay_propagation', label: '지연 전파' },
  { id: 'stop_records', label: '열차 기록' },
  { id: 'delay_alarms', label: '장시간 지연' },
  { id: 'event_log', label: '이벤트 로그' },
  { id: 'incident_log', label: '이례상황 이력' },
];

export default function ResultsPage() {
  const simId = useSimulationStore((s) => s.currentSimId);
  const simStatus = useSimulationStore((s) => s.simStatus);
  const [summary, setSummary] = useState(null);
  const [activeTab, setActiveTab] = useState('delay_heatmap');
  const [detailTrain, setDetailTrain] = useState(null);

  useEffect(() => {
    if (!simId || simStatus !== 'completed') {
      setSummary(null);
      return;
    }
    fetchJSON(`/simulations/${simId}/results/summary`).then(setSummary).catch(() => {});
  }, [simId, simStatus]);

  if (!simId) {
    return (
      <div style={{ padding: 40, textAlign: 'center', color: 'var(--color-text-muted)', background: 'var(--color-bg)', height: '100%' }}>
        시뮬레이션을 먼저 실행하세요
      </div>
    );
  }

  if (simStatus === 'running') {
    return (
      <div style={{ padding: 40, textAlign: 'center', color: 'var(--color-text-muted)', background: 'var(--color-bg)', height: '100%' }}>
        <Loader2 size={20} className="spinner" />
        <div style={{ marginTop: 8 }}>시뮬레이션 실행 중...</div>
      </div>
    );
  }

  if (simStatus !== 'completed') {
    return (
      <div style={{ padding: 40, textAlign: 'center', color: 'var(--color-text-muted)', background: 'var(--color-bg)', height: '100%' }}>
        결과 없음
      </div>
    );
  }

  const showCsvBtn = CSV_ENDPOINTS[activeTab];

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column', overflow: 'hidden', background: 'var(--color-bg)' }}>
      <ResultsHeader summary={summary} simId={simId} simStatus={simStatus} />
      
      <div style={{ padding: '20px 24px', flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        <SummaryCards summary={summary} />

        {/* Tab bar */}
        <div style={{ 
          display: 'flex', 
          gap: 24, 
          borderBottom: '1px solid var(--color-border)', 
          marginBottom: 16, 
          alignItems: 'center', 
          flexShrink: 0 
        }}>
          {TABS.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                style={{
                  padding: '12px 0 10px',
                  fontSize: 13,
                  fontWeight: active ? 700 : 500,
                  color: active ? 'var(--color-primary)' : 'var(--color-text-secondary)',
                  background: 'none',
                  border: 'none',
                  borderBottom: active ? '2px solid var(--color-primary)' : '2px solid transparent',
                  marginBottom: -1,
                  cursor: 'pointer',
                  whiteSpace: 'nowrap',
                  transition: 'all 0.2s',
                }}
              >
                {tab.label}
              </button>
            );
          })}
          <div style={{ flex: 1 }} />
          {showCsvBtn && (
            <button
              className="btn btn-sm"
              style={{ padding: '4px 10px', fontSize: 11, background: 'var(--color-surface)', border: '1px solid var(--color-border)', color: 'var(--color-text-secondary)' }}
              onClick={() => handleCSVDownload(simId, activeTab)}
            >
              <Download size={12} /> CSV
            </button>
          )}
        </div>

        {/* Tab content — fill remaining space */}
        <div style={{ flex: 1, overflow: 'auto', minHeight: 0 }}>
          {activeTab === 'delay_heatmap' && (
            <DelayHeatmap simId={simId} onTrainClick={(trn) => setDetailTrain(trn)} />
          )}
          {activeTab === 'delay_propagation' && (
            <DelayPropagation simId={simId} onTrainClick={(trn) => setDetailTrain(trn)} />
          )}
          {activeTab === 'stop_records' && <StopRecordsTable simId={simId} />}
          {activeTab === 'delay_alarms' && <DelayAlarmsTable simId={simId} />}
          {activeTab === 'event_log' && <EventLogTable simId={simId} />}
          {activeTab === 'incident_log' && <IncidentLogTable simId={simId} />}
        </div>
      </div>

      {/* Train detail slide panel */}
      {detailTrain && (
        <TrainDetailPanel
          simId={simId}
          trainNo={detailTrain}
          onClose={() => setDetailTrain(null)}
        />
      )}
    </div>
  );
}
