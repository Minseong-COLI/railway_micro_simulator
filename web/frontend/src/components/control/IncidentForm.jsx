import { useState, useEffect } from 'react';
import useSimulationStore from '../../store/simulationStore';
import { Plus, Save, X } from '../../utils/icons';

const TYPES = [
  { value: 'EMERGENCY_STOP', label: '비상정차' },
  { value: 'TC_FAULT', label: '궤도장애' },
  { value: 'SPEED_RESTRICT', label: '서행운전' },
];

function parseTriggerTime(t) {
  if (!t) return { h: '06', m: '00' };
  const timeStr = t.includes('T') ? t.slice(11) : t;
  const [h, m] = timeStr.split(':');
  return { h: h || '06', m: m || '00' };
}

export default function IncidentForm({ onAdd, onUpdate, onCancel, editIncident }) {
  const schedules = useSimulationStore((s) => s.schedules);
  const trackCircuits = useSimulationStore((s) => s.trackCircuits);
  const fetchSchedules = useSimulationStore((s) => s.fetchSchedules);
  const fetchTrackCircuits = useSimulationStore((s) => s.fetchTrackCircuits);

  useEffect(() => {
    fetchSchedules();
    fetchTrackCircuits();
  }, [fetchSchedules, fetchTrackCircuits]);

  const isEdit = !!editIncident;
  const initial = editIncident || {};
  const initTime = parseTriggerTime(initial.trigger_time);

  const [type, setType] = useState(initial.type || 'EMERGENCY_STOP');
  const [triggerHour, setTriggerHour] = useState(initTime.h);
  const [triggerMin, setTriggerMin] = useState(initTime.m);
  const [duration, setDuration] = useState(initial.duration_seconds ?? 3600);
  const [description, setDescription] = useState(initial.description || '');
  const [targetTrain, setTargetTrain] = useState(initial.target_train || '');
  const [targetTC, setTargetTC] = useState(initial.target_tc || '');
  const [targetTCs, setTargetTCs] = useState(
    Array.isArray(initial.target_tcs) ? initial.target_tcs.join(', ') : (initial.target_tcs || '')
  );
  const [speedFactor, setSpeedFactor] = useState(initial.speed_factor ?? 0.5);

  const handleSubmit = () => {
    const h = Math.max(0, Math.min(23, parseInt(triggerHour, 10) || 0));
    const mi = Math.max(0, Math.min(59, parseInt(triggerMin, 10) || 0));
    const timeStr = `${String(h).padStart(2, '0')}:${String(mi).padStart(2, '0')}:00`;
    const inc = {
      id: isEdit ? editIncident.id : `INC_${Date.now().toString(36).toUpperCase()}`,
      type,
      trigger_time: timeStr,
      duration_seconds: Number(duration),
      description,
    };

    if (type === 'EMERGENCY_STOP') {
      inc.target_train = targetTrain || undefined;
    } else if (type === 'TC_FAULT') {
      inc.target_tc = targetTC || undefined;
    } else if (type === 'SPEED_RESTRICT') {
      inc.target_tcs = targetTCs ? targetTCs.split(',').map((s) => s.trim()).filter(Boolean) : [];
      inc.speed_factor = Number(speedFactor);
    }

    if (isEdit && onUpdate) {
      onUpdate(inc);
    } else {
      onAdd(inc);
    }
  };

  const trainList = schedules || [];
  const tcList = trackCircuits || [];

  return (
    <div style={{
      border: '1px solid var(--sidebar-border)',
      borderRadius: 'var(--radius-md)',
      padding: 8,
      marginBottom: 8,
      background: 'var(--sidebar-bg)',
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
        <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--sidebar-text)' }}>
          {isEdit ? '이례상황 수정' : '이례상황 추가'}
        </span>
        <button className="btn-icon" onClick={onCancel}><X size={14} /></button>
      </div>

      {/* Type */}
      <div style={{ marginBottom: 6 }}>
        <label className="label">유형</label>
        <select value={type} onChange={(e) => setType(e.target.value)} style={{ width: '100%' }}>
          {TYPES.map((t) => (
            <option key={t.value} value={t.value}>{t.label}</option>
          ))}
        </select>
      </div>

      {/* Trigger time — time only */}
      <div style={{ marginBottom: 6 }}>
        <label className="label">발생 시각</label>
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          <input
            type="number"
            value={triggerHour}
            onChange={(e) => setTriggerHour(e.target.value)}
            style={{ width: 50, textAlign: 'center' }}
            min="0" max="23"
          />
          <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--sidebar-text)' }}>:</span>
          <input
            type="number"
            value={triggerMin}
            onChange={(e) => setTriggerMin(e.target.value)}
            style={{ width: 50, textAlign: 'center' }}
            min="0" max="59"
          />
          <span style={{ fontSize: 10, color: 'var(--sidebar-text-muted)', marginLeft: 4 }}>
            (날짜는 시뮬레이션 설정 기준)
          </span>
        </div>
      </div>

      {/* Duration */}
      <div style={{ marginBottom: 6 }}>
        <label className="label">지속 시간 (초)</label>
        <input
          type="number"
          value={duration}
          onChange={(e) => setDuration(e.target.value)}
          style={{ width: '100%' }}
          min="1"
        />
      </div>

      {/* Type-specific fields */}
      {type === 'EMERGENCY_STOP' && (
        <div style={{ marginBottom: 6 }}>
          <label className="label">대상 열차</label>
          <select value={targetTrain} onChange={(e) => setTargetTrain(e.target.value)} style={{ width: '100%' }}>
            <option value="">선택...</option>
            {trainList.map((s) => (
              <option key={s.trn_no} value={s.trn_no}>{s.trn_no} ({s.direction === 'DOWN' ? '하행' : '상행'})</option>
            ))}
          </select>
        </div>
      )}

      {type === 'TC_FAULT' && (
        <div style={{ marginBottom: 6 }}>
          <label className="label">대상 궤도회로</label>
          <input
            type="text"
            value={targetTC}
            onChange={(e) => setTargetTC(e.target.value)}
            placeholder="예: E_T_2033B"
            style={{ width: '100%' }}
            list="tc-list"
          />
          <datalist id="tc-list">
            {tcList.slice(0, 100).map((tc) => (
              <option key={tc.lncr_nm} value={tc.lncr_nm} />
            ))}
          </datalist>
        </div>
      )}

      {type === 'SPEED_RESTRICT' && (
        <>
          <div style={{ marginBottom: 6 }}>
            <label className="label">대상 궤도회로 (쉼표 구분)</label>
            <input
              type="text"
              value={targetTCs}
              onChange={(e) => setTargetTCs(e.target.value)}
              placeholder="예: E_T_2033B, E_T_2034B"
              style={{ width: '100%' }}
            />
          </div>
          <div style={{ marginBottom: 6 }}>
            <label className="label">속도 배율 (0~1)</label>
            <input
              type="number"
              value={speedFactor}
              onChange={(e) => setSpeedFactor(e.target.value)}
              style={{ width: '100%' }}
              min="0" max="1" step="0.1"
            />
          </div>
        </>
      )}

      {/* Description */}
      <div style={{ marginBottom: 8 }}>
        <label className="label">설명 (선택)</label>
        <input
          type="text"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          style={{ width: '100%' }}
          placeholder="이례상황 설명"
        />
      </div>

      <button
        className="btn btn-primary btn-sm"
        style={{ width: '100%', justifyContent: 'center' }}
        onClick={handleSubmit}
      >
        {isEdit ? <><Save size={12} /> 수정</> : <><Plus size={12} /> 추가</>}
      </button>
    </div>
  );
}
