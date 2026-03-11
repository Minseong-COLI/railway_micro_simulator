import { useEffect } from 'react';
import useSimulationStore from '../store/simulationStore';

/**
 * Hook to load TG data when simulation is completed.
 * Returns { tgData, loading }
 */
export default function useTGData() {
  const currentSimId = useSimulationStore((s) => s.currentSimId);
  const simStatus = useSimulationStore((s) => s.simStatus);
  const tgData = useSimulationStore((s) => s.tgData);
  const fetchTGData = useSimulationStore((s) => s.fetchTGData);

  useEffect(() => {
    if (currentSimId && simStatus === 'completed' && !tgData) {
      fetchTGData();
    }
  }, [currentSimId, simStatus, tgData, fetchTGData]);

  return {
    tgData,
    loading: simStatus === 'completed' && !tgData,
  };
}
