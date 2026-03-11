import { create } from 'zustand';
import { fetchJSON, postJSON, deleteJSON } from '../api/client';
import { connectSimulation } from '../api/websocket';
import useToastStore from './toastStore';

const toast = (msg, type) => useToastStore.getState().addToast(msg, type);

const useSimulationStore = create((set, get) => ({
  // --- Simulation state ---
  currentSimId: null,
  simStatus: 'idle', // 'idle' | 'running' | 'completed' | 'failed'
  simError: null,
  summary: null,
  simulations: [],

  // --- Simulation params ---
  simParams: {
    model: 'lstm',
    seed: 42,
    date: '2025-03-06',
    trainFilter: null,
    maxEvents: null,
  },

  // --- TG state ---
  tgData: null,
  selectedTrain: null,
  tgFilters: {
    showDown: true,
    showUp: true,
    showDownPhysics: true,
    showUpPhysics: true,
    showIncidents: true,
    showSchedule: true,
    showActual: false,
    hiddenGroups: new Set(),
    searchQuery: '',
  },

  // --- LS state ---
  lsTime: null,
  lsState: null,

  // --- Streaming progress ---
  simProgress: null, // { processed, sim_time }
  simTimeRange: null, // { start, end } from init message
  streamingTG: null, // accumulated { trn_no: [{time, distance_km}] }
  _ws: null, // WebSocket instance (internal)

  // --- Incidents ---
  incidents: [],
  incidentFile: null,

  // --- Static data (cached) ---
  stations: null,
  schedules: null,
  trackCircuits: null,
  scheduleDates: null,

  // ===================== Actions =====================

  setSimParam: (key, value) =>
    set((s) => ({ simParams: { ...s.simParams, [key]: value } })),

  // --- Run simulation (WebSocket streaming) ---
  runSimulation: () => {
    const { simParams, incidents, _ws } = get();

    // Close existing connection if any
    if (_ws) {
      try { _ws.close(); } catch { /* ignore */ }
    }

    set({
      simStatus: 'running',
      simError: null,
      simProgress: null,
      streamingTG: null,
      summary: null,
      tgData: null,
      lsTime: null,
      lsState: null,
      selectedTrain: null,
      currentSimId: null,
    });

    // Auto-attach/replace date in incident trigger_times to match simulation date
    const date = simParams.date || '2025-03-06';
    const resolvedIncidents = incidents.length > 0
      ? incidents.map((inc) => {
          const t = inc.trigger_time || '';
          // Extract time portion (HH:MM:SS or HH:MM) and always prepend sim date
          const timePart = t.includes('T') ? t.slice(t.indexOf('T') + 1) : t;
          return { ...inc, trigger_time: `${date}T${timePart}` };
        })
      : undefined;

    const params = {
      model: simParams.model,
      seed: simParams.seed,
      date,
      max_events: simParams.maxEvents || undefined,
      incidents: resolvedIncidents,
    };

    const ws = connectSimulation(params, {
      onInit: (msg) => {
        if (msg.time_range) {
          set({ simTimeRange: msg.time_range });
        }
      },
      onProgress: (msg) => {
        set((s) => {
          // Merge new TG points into accumulated streamingTG
          const merged = { ...(s.streamingTG || {}) };
          if (msg.tg_points) {
            for (const [trn, pts] of Object.entries(msg.tg_points)) {
              merged[trn] = [...(merged[trn] || []), ...pts];
            }
          }
          return {
            simProgress: { processed: msg.processed, sim_time: msg.sim_time },
            streamingTG: merged,
          };
        });
      },
      onCompleted: (msg) => {
        set({
          currentSimId: msg.sim_id,
          simStatus: 'completed',
          summary: msg.summary,
          simProgress: null,
          simTimeRange: null,
          streamingTG: null,
          _ws: null,
        });
        // Load full TG data + simulations list
        get().fetchTGData();
        get().fetchSimulations();
        toast('시뮬레이션 완료', 'success');
      },
      onError: (message) => {
        set({
          simStatus: 'failed',
          simError: message,
          simProgress: null,
          simTimeRange: null,
          _ws: null,
        });
        toast(`시뮬레이션 실행 실패: ${message}`);
      },
    });

    set({ _ws: ws });
  },

  // --- Fetch simulation list ---
  fetchSimulations: async () => {
    try {
      const data = await fetchJSON('/simulations');
      set({ simulations: Array.isArray(data) ? data : [] });
    } catch {
      // ignore
    }
  },

  // --- Select simulation ---
  selectSimulation: (simId) => {
    set({
      currentSimId: simId,
      simStatus: 'completed',
      summary: null,
      tgData: null,
      lsTime: null,
      lsState: null,
      selectedTrain: null,
    });
    get().fetchSummary(simId);
  },

  // --- Delete simulation ---
  deleteSimulation: async (simId) => {
    try {
      await deleteJSON(`/simulations/${simId}`);
      const { currentSimId } = get();
      if (currentSimId === simId) {
        set({ currentSimId: null, simStatus: 'idle', summary: null, tgData: null });
      }
      get().fetchSimulations();
    } catch (err) {
      toast(`삭제 실패: ${err.message}`);
    }
  },

  // --- Fetch summary ---
  fetchSummary: async (simId) => {
    try {
      const data = await fetchJSON(`/simulations/${simId}/results/summary`);
      const incidentsInput = data.incidents_input || [];
      delete data.incidents_input;
      set({ summary: data });
      // Load incidents from this simulation into the editor
      set({ incidents: incidentsInput, incidentFile: null });
    } catch {
      // ignore
    }
  },

  // --- TG data ---
  fetchTGData: async () => {
    const { currentSimId } = get();
    if (!currentSimId) return;
    try {
      const data = await fetchJSON(`/simulations/${currentSimId}/results/tg_data`);
      set({ tgData: data });
    } catch (err) {
      toast(`TG 데이터 로드 실패: ${err.message}`);
    }
  },

  setSelectedTrain: (trn) => set({ selectedTrain: trn }),

  setTGFilter: (key, value) =>
    set((s) => ({ tgFilters: { ...s.tgFilters, [key]: value } })),

  toggleTGGroup: (group) =>
    set((s) => {
      const next = new Set(s.tgFilters.hiddenGroups);
      if (next.has(group)) next.delete(group);
      else next.add(group);
      return { tgFilters: { ...s.tgFilters, hiddenGroups: next } };
    }),

  // --- LS data ---
  fetchStateAt: async (time) => {
    const { currentSimId } = get();
    if (!currentSimId) return;
    set({ lsTime: time });
    try {
      const data = await fetchJSON(
        `/simulations/${currentSimId}/results/state_at?time=${encodeURIComponent(time)}`
      );
      set({ lsState: data });
    } catch {
      // ignore
    }
  },

  // --- Incidents ---
  setIncidents: (incidents) => set({ incidents }),

  addIncident: (incident) =>
    set((s) => ({ incidents: [...s.incidents, incident] })),

  removeIncident: (id) =>
    set((s) => ({ incidents: s.incidents.filter((inc) => inc.id !== id) })),

  updateIncident: (id, updates) =>
    set((s) => ({
      incidents: s.incidents.map((inc) =>
        inc.id === id ? { ...inc, ...updates } : inc
      ),
    })),

  loadIncidentFile: async (filename) => {
    try {
      const data = await fetchJSON(`/incidents/files/${filename}`);
      set({ incidents: data.incidents || [], incidentFile: filename });
    } catch (err) {
      toast(`이례상황 파일 로드 실패: ${err.message}`);
    }
  },

  saveIncidentFile: async (filename) => {
    const { incidents } = get();
    try {
      await postJSON(`/incidents/files/${filename}`, { incidents });
      set({ incidentFile: filename });
      toast('이례상황 파일 저장 완료', 'success');
    } catch (err) {
      toast(`이례상황 파일 저장 실패: ${err.message}`);
    }
  },

  fetchIncidentFiles: async () => {
    try {
      const data = await fetchJSON('/incidents/files');
      return data.files || [];
    } catch {
      return [];
    }
  },

  // --- Static data ---
  fetchStations: async () => {
    if (get().stations) return;
    try {
      const data = await fetchJSON('/static/stations');
      set({ stations: data });
    } catch {
      // ignore
    }
  },

  fetchSchedules: async () => {
    if (get().schedules) return;
    try {
      const data = await fetchJSON('/static/schedules');
      set({ schedules: data });
    } catch {
      // ignore
    }
  },

  fetchTrackCircuits: async () => {
    if (get().trackCircuits) return;
    try {
      const data = await fetchJSON('/static/track_circuits');
      set({ trackCircuits: data });
    } catch {
      // ignore
    }
  },

  fetchScheduleDates: async () => {
    if (get().scheduleDates) return;
    try {
      const data = await fetchJSON('/static/schedule_dates');
      set({ scheduleDates: data.dates || [] });
    } catch {
      // ignore
    }
  },
}));

export default useSimulationStore;
