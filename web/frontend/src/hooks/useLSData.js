import { useEffect, useRef, useState, useCallback } from 'react';
import { fetchJSON } from '../api/client';
import useSimulationStore from '../store/simulationStore';

/**
 * Hook for LS view data management.
 * - Loads track_layout once (cached)
 * - Fetches state_at with sequence counter (no abort — stale responses ignored)
 * - Auto-play uses immediate fetch; slider drag uses debounced fetch
 */
export default function useLSData() {
  const currentSimId = useSimulationStore((s) => s.currentSimId);
  const simStatus = useSimulationStore((s) => s.simStatus);
  const tgData = useSimulationStore((s) => s.tgData);

  const [trackLayout, setTrackLayout] = useState(null);
  const [stateAt, setStateAt] = useState(null);
  const [currentTime, setCurrentTime] = useState(null);
  const [loading, setLoading] = useState(false);

  const seqRef = useRef(0);
  const debounceRef = useRef(null);
  const skipEffectRef = useRef(false); // skip useEffect fetch after immediate

  const timeRange = tgData?.time_range
    ? { start: tgData.time_range.start, end: tgData.time_range.end }
    : null;

  // Load track layout once
  useEffect(() => {
    fetchJSON('/static/track_layout')
      .then(setTrackLayout)
      .catch(() => {});
  }, []);

  // Initialize time to simulation start
  useEffect(() => {
    if (timeRange && !currentTime) {
      setCurrentTime(timeRange.start);
    }
  }, [timeRange, currentTime]);

  // Reset when sim changes
  useEffect(() => {
    setStateAt(null);
    setCurrentTime(null);
  }, [currentSimId]);

  // Core fetch
  const doFetch = useCallback(
    (time) => {
      if (!currentSimId || simStatus !== 'completed' || !time) return;
      const seq = ++seqRef.current;
      setLoading(true);

      fetch(`/api/simulations/${currentSimId}/results/state_at?time=${encodeURIComponent(time)}`)
        .then((res) => {
          if (!res.ok) throw new Error(`${res.status}`);
          return res.json();
        })
        .then((data) => {
          if (seq === seqRef.current) {
            setStateAt(data);
            setLoading(false);
          }
        })
        .catch(() => {
          if (seq === seqRef.current) setLoading(false);
        });
    },
    [currentSimId, simStatus]
  );

  // Debounced fetch (for slider drag)
  const fetchDebounced = useCallback(
    (time) => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(() => doFetch(time), 200);
    },
    [doFetch]
  );

  // Fetch when time changes (slider drag path)
  useEffect(() => {
    if (skipEffectRef.current) {
      skipEffectRef.current = false;
      return;
    }
    if (currentTime) fetchDebounced(currentTime);
  }, [currentTime, fetchDebounced]);

  // Cleanup
  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  return {
    trackLayout,
    stateAt,
    currentTime,
    setCurrentTime,
    timeRange,
    loading,
    // Auto-play: immediate fetch, skip the useEffect debounced path
    fetchStateImmediate: (time) => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
      skipEffectRef.current = true;
      setCurrentTime(time);
      doFetch(time);
    },
  };
}
