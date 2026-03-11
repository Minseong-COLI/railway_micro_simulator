import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import useSimulationStore from '../../store/simulationStore';
import SimulationControl from '../control/SimulationControl';
import IncidentEditor from '../control/IncidentEditor';
import { BarChart3, MapPin, FileText, ChevronDown, ChevronRight, Train, Trash2, Activity, Settings, AlertTriangle, Clock } from '../../utils/icons';
import krMark from '../../../KR mark.png';

const NAV_ITEMS = [
  { path: '/tg', label: 'TG 다이어그램', desc: '열차운행선도', icon: BarChart3 },
  { path: '/ls', label: '운행 재생', desc: '선로 현황 재생', icon: MapPin },
  { path: '/results', label: '결과 조회', desc: '통계 및 분석', icon: FileText },
];

export default function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const simulations = useSimulationStore((s) => s.simulations);
  const currentSimId = useSimulationStore((s) => s.currentSimId);
  const selectSimulation = useSimulationStore((s) => s.selectSimulation);
  const fetchSimulations = useSimulationStore((s) => s.fetchSimulations);
  const deleteSimulation = useSimulationStore((s) => s.deleteSimulation);

  const [simOpen, setSimOpen] = useState(true);
  const [incidentOpen, setIncidentOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);

  useEffect(() => {
    fetchSimulations();
  }, [fetchSimulations]);

  return (
    <aside style={{
      width: 'var(--sidebar-width)',
      background: 'var(--sidebar-bg)',
      display: 'flex',
      flexDirection: 'column',
      overflow: 'hidden',
      flexShrink: 0,
      boxShadow: 'var(--shadow-sidebar)',
      zIndex: 10,
      borderRight: '1px solid var(--sidebar-border)',
    }}>
      {/* ── Branding ── */}
      <div style={{
        padding: '20px 20px 18px',
        display: 'flex',
        alignItems: 'center',
        gap: 12,
        borderBottom: '1px solid var(--sidebar-border)',
      }}>
        <div style={{
          width: 36, height: 36,
          borderRadius: 4,
          background: 'var(--sidebar-accent)', // Use green accent for logo bg
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          flexShrink: 0,
          boxShadow: 'inset 0 0 0 1px rgba(0,0,0,0.1)',
        }}>
          <img src={krMark} alt="KR" style={{ width: 22, height: 'auto', filter: 'brightness(100)' }} />
        </div>
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <div style={{ fontWeight: 700, fontSize: 16, color: 'var(--sidebar-brand-text)', lineHeight: 1.1 }}>
            제2철도관제센터
          </div>
          <div style={{ fontSize: 10, color: 'var(--sidebar-text-muted)', letterSpacing: '0.2px', marginTop: 2, fontWeight: 500 }}>
            KOREA NATIONAL RAILWAY
          </div>
        </div>
      </div>

      {/* ── Navigation ── */}
      <div style={{ padding: '20px 16px 8px', fontSize: 11, fontWeight: 600, color: 'var(--sidebar-text-muted)', textTransform: 'uppercase', letterSpacing: '1px' }}>
        메뉴
      </div>
      <nav style={{ padding: '0 10px 10px' }}>
        {NAV_ITEMS.map(({ path, label, desc, icon: Icon }) => {
          const active = location.pathname === path;
          const greenPoint = 'var(--sidebar-accent)';
          return (
            <button
              key={path}
              onClick={() => navigate(path)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 12,
                width: '100%',
                padding: '12px 14px',
                marginBottom: 4,
                border: 'none',
                borderRadius: 'var(--radius-md)',
                background: active ? 'var(--sidebar-bg-active)' : 'transparent',
                cursor: 'pointer',
                textAlign: 'left',
                transition: 'all 0.2s',
                position: 'relative',
              }}
              onMouseEnter={(e) => { if (!active) e.currentTarget.style.background = 'var(--sidebar-bg-hover)'; }}
              onMouseLeave={(e) => { if (!active) e.currentTarget.style.background = 'transparent'; }}
            >
              <div style={{
                width: 32, height: 32,
                borderRadius: 'var(--radius-sm)',
                background: active ? 'var(--sidebar-bg-active)' : 'var(--sidebar-section-bg)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                flexShrink: 0,
                transition: 'background 0.2s',
              }}>
                <Icon size={16} style={{ color: active ? greenPoint : 'var(--sidebar-text-muted)' }} />
              </div>
              <div style={{ flex: 1 }}>
                <div style={{
                  fontSize: 14,
                  fontWeight: active ? 700 : 500,
                  color: active ? greenPoint : 'var(--sidebar-text)',
                  lineHeight: 1.3,
                }}>
                  {label}
                </div>
                <div style={{
                  fontSize: 11,
                  color: active ? greenPoint : 'var(--sidebar-text-muted)',
                  opacity: active ? 0.7 : 1,
                  lineHeight: 1.2,
                }}>
                  {desc}
                </div>
              </div>
              {active && (
                <div style={{
                  width: 4, height: 24,
                  borderRadius: 2,
                  background: greenPoint,
                  marginLeft: 'auto',
                  flexShrink: 0,
                  position: 'absolute',
                  right: 12,
                }} />
              )}
            </button>
          );
        })}
      </nav>

      {/* ── Divider ── */}
      <div style={{ height: 1, background: 'var(--sidebar-border)', margin: '4px 16px 0' }} />

      {/* ── Scrollable panels ── */}
      <div className="sidebar-scroll" style={{ flex: 1, overflow: 'auto', paddingTop: 4 }}>
        {/* Simulation Control */}
        <SectionHeader icon={Settings} label="시뮬레이션 설정" open={simOpen} onToggle={() => setSimOpen(!simOpen)} />
        {simOpen && (
          <div className="sidebar-panel">
            <SimulationControl />
          </div>
        )}

        {/* Incident Editor */}
        <SectionHeader icon={AlertTriangle} label="이례상황 설정" open={incidentOpen} onToggle={() => setIncidentOpen(!incidentOpen)} />
        {incidentOpen && (
          <div className="sidebar-panel">
            <IncidentEditor />
          </div>
        )}

        {/* Simulation History */}
        <SectionHeader
          icon={Clock}
          label="실행 이력"
          open={historyOpen}
          onToggle={() => setHistoryOpen(!historyOpen)}
          badge={simulations.length > 0 ? simulations.length : null}
        />
        {historyOpen && (
          <div className="sidebar-panel" style={{ padding: '4px 12px 12px' }}>
            {simulations.length === 0 && (
              <p style={{ fontSize: 12, color: 'var(--sidebar-text-muted)', padding: '8px 0' }}>
                실행 이력 없음
              </p>
            )}
            {simulations.map((sim) => {
              const active = sim.id === currentSimId;
              const model = (sim.params?.model || 'random').toUpperCase();
              const seed = sim.params?.seed ?? '?';
              const incCnt = sim.params?.incident_count || 0;
              const dateStr = sim.created_at?.slice(5, 16)?.replace('T', ' ') || '';
              const elapsed = sim.summary?.elapsed_seconds;
              const elapsedStr = elapsed != null
                ? (elapsed < 60 ? `${elapsed.toFixed(1)}s` : `${Math.floor(elapsed / 60)}m${Math.round(elapsed % 60)}s`)
                : null;
              const hasData = sim.has_data !== false;
              const statusLabel = sim.status === 'completed'
                ? (hasData ? '완료' : '만료')
                : sim.status === 'failed' ? '실패' : sim.status;
              const statusColor = sim.status === 'completed'
                ? (hasData ? 'var(--color-success)' : 'var(--sidebar-text-muted)')
                : sim.status === 'failed' ? 'var(--color-danger)' : 'var(--sidebar-text-muted)';

              return (
                <div
                  key={sim.id}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4,
                    marginBottom: 4,
                  }}
                >
                  <button
                    onClick={() => selectSimulation(sim.id)}
                      style={{
                        flex: 1,
                        textAlign: 'left',
                        padding: '10px 12px',
                        borderRadius: 'var(--radius-md)',
                        background: active ? 'var(--sidebar-bg-active)' : 'var(--sidebar-section-bg)',
                        cursor: 'pointer',
                        transition: 'all 0.15s',
                        border: active ? '1px solid var(--sidebar-accent)' : '1px solid var(--sidebar-border)',
                      }}
                    onMouseEnter={(e) => { if (!active) e.currentTarget.style.background = 'var(--sidebar-bg-hover)'; }}
                    onMouseLeave={(e) => { e.currentTarget.style.background = active ? 'var(--sidebar-bg-active)' : 'var(--sidebar-section-bg)'; }}
                  >
                    <div style={{
                      fontSize: 13,
                      fontWeight: 700,
                      color: active ? 'var(--sidebar-accent)' : 'var(--sidebar-brand-text)',
                    }}>
                      {model}{model === 'RANDOM' ? ` seed:${seed}` : ''}{incCnt > 0 ? ` +이례${incCnt}건` : ''}
                    </div>
                    <div style={{
                      fontSize: 11,
                      color: 'var(--sidebar-text-muted)',
                      display: 'flex',
                      gap: 8,
                      marginTop: 4,
                    }}>
                      <span>{dateStr}</span>
                      <span style={{ color: statusColor, fontWeight: 600 }}>{statusLabel}</span>
                      {elapsedStr && <span style={{ opacity: 0.7 }}>{elapsedStr}</span>}
                    </div>
                  </button>
                  <button
                    className="btn-icon"
                    onClick={(e) => { e.stopPropagation(); deleteSimulation(sim.id); }}
                    style={{ flexShrink: 0, padding: 6, color: 'var(--sidebar-text-muted)' }}
                    title="삭제"
                    onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--color-danger)'; }}
                    onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--sidebar-text-muted)'; }}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* ── Footer ── */}
      <div style={{
        padding: '12px 16px',
        borderTop: '1px solid var(--sidebar-border)',
        display: 'flex',
        alignItems: 'center',
        gap: 8,
        fontSize: 11,
        color: 'var(--sidebar-text-muted)',
        background: 'var(--sidebar-bg)',
      }}>
        <Activity size={12} />
        <span>v1.0 &middot; 경부선 광명~대전</span>
      </div>
    </aside>
  );
}

function SectionHeader({ icon: Icon, label, open, onToggle, badge }) {
  const ChevronIcon = open ? ChevronDown : ChevronRight;
  return (
    <button
      onClick={onToggle}
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 10,
        width: '100%',
        padding: '12px 16px',
        border: 'none',
        background: 'transparent',
        cursor: 'pointer',
        fontSize: 13,
        fontWeight: 600,
        color: 'var(--sidebar-text-muted)',
        transition: 'color 0.2s',
      }}
      onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--sidebar-brand-text)'; }}
      onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--sidebar-text-muted)'; }}
    >
      {Icon && <Icon size={16} style={{ opacity: 0.7 }} />}
      <span style={{ flex: 1, textAlign: 'left' }}>{label}</span>
      {badge != null && (
        <span style={{
          background: 'var(--sidebar-section-bg)',
          color: 'var(--sidebar-brand-text)',
          border: '1px solid var(--sidebar-border)',
          padding: '1px 8px',
          borderRadius: 9999,
          fontSize: 11,
          fontWeight: 700,
          marginRight: 6,
        }}>
          {badge}
        </span>
      )}
      <ChevronIcon size={14} style={{ flexShrink: 0, opacity: 0.5 }} />
    </button>
  );
}
