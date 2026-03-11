import { useState, useEffect } from 'react';
import useSimulationStore from '../../store/simulationStore';
import IncidentForm from './IncidentForm';
import { Plus, Save, Trash2, AlertTriangle, FolderOpen } from '../../utils/icons';

const INCIDENT_TYPE_LABELS = {
  EMERGENCY_STOP: '비상정차',
  TC_FAULT: '궤도장애',
  SPEED_RESTRICT: '서행운전',
};

function fmtTriggerTime(t) {
  if (!t) return '';
  if (t.includes('T')) return t.slice(11, 16);
  return t.slice(0, 5);
}

export default function IncidentEditor() {
  const incidents = useSimulationStore((s) => s.incidents);
  const incidentFile = useSimulationStore((s) => s.incidentFile);
  const addIncident = useSimulationStore((s) => s.addIncident);
  const removeIncident = useSimulationStore((s) => s.removeIncident);
  const updateIncident = useSimulationStore((s) => s.updateIncident);
  const loadIncidentFile = useSimulationStore((s) => s.loadIncidentFile);
  const saveIncidentFile = useSimulationStore((s) => s.saveIncidentFile);
  const fetchIncidentFiles = useSimulationStore((s) => s.fetchIncidentFiles);

  const [files, setFiles] = useState([]);
  const [saveName, setSaveName] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [editingIncident, setEditingIncident] = useState(null);

  useEffect(() => {
    fetchIncidentFiles().then(setFiles);
  }, [fetchIncidentFiles]);

  const handleSelectFile = (e) => {
    const file = e.target.value;
    if (file) {
      loadIncidentFile(file);
      setEditingIncident(null);
      setShowForm(false);
      // reset select back so same file can be re-selected
      e.target.value = '';
    }
  };

  const handleSave = () => {
    const name = saveName.trim() || incidentFile || 'my_incidents';
    const filename = name.endsWith('.json') ? name : `${name}.json`;
    saveIncidentFile(filename);
    setSaveName('');
    fetchIncidentFiles().then(setFiles);
  };

  const handleAddIncident = (incident) => {
    addIncident(incident);
    setShowForm(false);
  };

  const handleClickEdit = (inc) => {
    setEditingIncident(inc);
    setShowForm(false);
  };

  const handleUpdateIncident = (updated) => {
    updateIncident(updated.id, updated);
    setEditingIncident(null);
  };

  const handleCancelEdit = () => {
    setEditingIncident(null);
    setShowForm(false);
  };

  const handleStartAdd = () => {
    setEditingIncident(null);
    setShowForm(true);
  };

  const isFormVisible = showForm || editingIncident;

  return (
    <div style={{ padding: '8px 12px 12px' }}>
      {/* Scenario load (select-to-load) */}
      <div style={{ marginBottom: 8 }}>
        <select
          defaultValue=""
          onChange={handleSelectFile}
          style={{ width: '100%', fontSize: 12 }}
        >
          <option value="" disabled>저장된 시나리오 불러오기...</option>
          {files.map((f) => (
            <option key={f} value={f}>{f.replace(/\.json$/, '')}</option>
          ))}
        </select>
      </div>

      {/* Current scenario name */}
      {incidentFile && (
        <div style={{
          fontSize: 11,
          color: 'var(--sidebar-text-muted)',
          marginBottom: 6,
          display: 'flex',
          alignItems: 'center',
          gap: 4,
        }}>
          <FolderOpen size={10} />
          <span className="mono">{incidentFile.replace(/\.json$/, '')}</span>
        </div>
      )}

      {/* Incident list */}
      {incidents.length === 0 ? (
        <p style={{ fontSize: 12, color: 'var(--sidebar-text-muted)', marginBottom: 8 }}>
          설정된 이례상황 없음
        </p>
      ) : (
        <div style={{ marginBottom: 8 }}>
          {incidents.map((inc) => {
            const isEditing = editingIncident?.id === inc.id;
            return (
              <div
                key={inc.id}
                onClick={() => handleClickEdit(inc)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  padding: '6px 8px',
                  marginBottom: 2,
                  background: isEditing ? 'var(--sidebar-bg-active)' : 'var(--sidebar-section-bg)',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: 11,
                  cursor: 'pointer',
                  border: isEditing ? '1px solid var(--sidebar-accent)' : '1px solid transparent',
                  transition: 'background 0.15s, border-color 0.15s',
                }}
                onMouseEnter={(e) => { if (!isEditing) e.currentTarget.style.background = 'var(--sidebar-bg-hover)'; }}
                onMouseLeave={(e) => { if (!isEditing) e.currentTarget.style.background = 'var(--sidebar-section-bg)'; }}
              >
                <AlertTriangle size={12} style={{ color: '#fbbf24', flexShrink: 0 }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontWeight: 500, color: 'var(--sidebar-text)' }}>
                    {INCIDENT_TYPE_LABELS[inc.type] || inc.type}
                  </div>
                  <div style={{ color: 'var(--sidebar-text-muted)' }} className="mono">
                    {fmtTriggerTime(inc.trigger_time)} | {inc.duration_seconds}초
                    {inc.target_train && ` | ${inc.target_train}`}
                    {inc.target_tc && ` | ${inc.target_tc}`}
                  </div>
                </div>
                <button
                  className="btn-icon"
                  onClick={(e) => { e.stopPropagation(); removeIncident(inc.id); if (isEditing) setEditingIncident(null); }}
                  style={{ color: 'var(--sidebar-text-muted)' }}
                  onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--color-danger)'; }}
                  onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--sidebar-text-muted)'; }}
                >
                  <Trash2 size={12} />
                </button>
              </div>
            );
          })}
        </div>
      )}

      {/* Edit form */}
      {editingIncident && (
        <IncidentForm
          key={editingIncident.id}
          editIncident={editingIncident}
          onUpdate={handleUpdateIncident}
          onCancel={handleCancelEdit}
        />
      )}

      {/* Add form */}
      {showForm && !editingIncident && (
        <IncidentForm
          onAdd={handleAddIncident}
          onCancel={handleCancelEdit}
        />
      )}

      {/* Add button */}
      {!isFormVisible && (
        <button
          className="btn btn-sm"
          style={{ width: '100%', justifyContent: 'center', marginBottom: 8 }}
          onClick={handleStartAdd}
        >
          <Plus size={12} /> 이례상황 추가
        </button>
      )}

      {/* Save */}
      {incidents.length > 0 && (
        <div style={{ display: 'flex', gap: 4 }}>
          <input
            type="text"
            placeholder={incidentFile ? incidentFile.replace(/\.json$/, '') : '시나리오 이름'}
            value={saveName}
            onChange={(e) => setSaveName(e.target.value)}
            style={{ flex: 1, fontSize: 12 }}
          />
          <button className="btn btn-sm" onClick={handleSave}>
            <Save size={12} /> 저장
          </button>
        </div>
      )}
    </div>
  );
}
