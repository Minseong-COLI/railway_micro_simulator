import { useState, useEffect, useRef, useCallback } from 'react';
import { Play, Pause, SkipBack, SkipForward } from '../../utils/icons';

const SPEEDS = [1, 2, 5, 10, 30];

const INCIDENT_COLORS = {
  EMERGENCY_STOP: { bg: 'rgba(239, 68, 68, 0.5)', border: '#ef4444', label: '긴급정지' },
  TC_FAULT:       { bg: 'rgba(251, 191, 36, 0.5)', border: '#fbbf24', label: 'TC장애' },
  SPEED_RESTRICT: { bg: 'rgba(249, 115, 22, 0.5)', border: '#f97316', label: '서행' },
};

export default function TimeSlider({ currentTime, timeRange, onChange, onImmediateChange, incidents = [] }) {
  const [playing, setPlaying] = useState(false);
  const [speedIdx, setSpeedIdx] = useState(0);
  const intervalRef = useRef(null);

  // Parse naive ISO strings as-is (no timezone conversion)
  const parseNaive = (s) => {
    // "2026-03-06T05:32:00" → treat as local epoch ms
    const d = new Date(s);
    // Compensate: JS parses no-Z as local, but we want to keep the face value
    return d.getTime();
  };

  const startMs = parseNaive(timeRange.start);
  const endMs = parseNaive(timeRange.end);
  const currentMs = currentTime ? parseNaive(currentTime) : startMs;

  const pct = endMs > startMs ? ((currentMs - startMs) / (endMs - startMs)) * 100 : 0;

  // Display: extract HH:MM:SS directly from the ISO string (no timezone shift)
  const timeStr = currentTime
    ? currentTime.replace(/.*T/, '').replace(/\.\d+$/, '')
    : '--:--:--';

  // Convert ms back to naive ISO string (matching event_log format)
  const msToIso = (ms) => {
    const d = new Date(ms);
    const pad = (n, len = 2) => String(n).padStart(len, '0');
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) +
      'T' + pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
  };

  const handleSlider = (e) => {
    const val = Number(e.target.value);
    const ms = startMs + (val / 1000) * (endMs - startMs);
    onChange(msToIso(ms));
  };

  const step = useCallback(
    (minutes) => {
      const next = currentMs + minutes * 60 * 1000;
      const clamped = Math.min(Math.max(next, startMs), endMs);
      onImmediateChange(msToIso(clamped));
      if (clamped >= endMs) setPlaying(false);
    },
    [currentMs, startMs, endMs, onImmediateChange]
  );

  // Auto-play — tick every 500ms, step = speed * 0.5 minutes per tick
  // At ×1: 30sec/tick (catches 90sec dwells), ×5: 2.5min/tick, ×10: 5min, ×30: 15min
  useEffect(() => {
    if (playing) {
      const speed = SPEEDS[speedIdx];
      intervalRef.current = setInterval(() => {
        step(speed * 0.5);
      }, 500);
    }
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [playing, speedIdx, step]);

  const togglePlay = () => setPlaying(!playing);
  const cycleSpeed = () => setSpeedIdx((i) => (i + 1) % SPEEDS.length);

  return (
    <div style={{
      background: 'var(--color-surface)',
      borderTop: '1px solid var(--color-border)',
      padding: '12px 16px 16px',
      display: 'flex',
      alignItems: 'center',
      gap: 12,
      flexShrink: 0,
    }}>
      {/* Current time */}
      <span style={{
        fontFamily: "'SF Mono', 'Consolas', monospace",
        fontSize: 14,
        fontWeight: 600,
        color: 'var(--color-text)',
        minWidth: 72,
      }}>
        {timeStr}
      </span>

      {/* Controls */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
        <SliderButton onClick={() => step(-1)} title="-1분">
          <SkipBack size={14} />
        </SliderButton>

        <SliderButton onClick={togglePlay} title={playing ? '일시정지' : '재생'} highlight={playing}>
          {playing ? <Pause size={14} /> : <Play size={14} />}
        </SliderButton>

        <SliderButton onClick={() => step(1)} title="+1분">
          <SkipForward size={14} />
        </SliderButton>
      </div>

      {/* Slider with incident markers */}
      <div
        style={{ flex: 1, position: 'relative', height: 20, cursor: 'pointer' }}
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const x = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
          const ms = startMs + x * (endMs - startMs);
          onImmediateChange(msToIso(ms));
        }}
      >
        {/* Track background */}
        <div style={{
          position: 'absolute', top: 8, left: 0, right: 0, height: 4,
          background: 'var(--color-border)', borderRadius: 2,
        }} />

        {/* Incident markers */}
        {incidents.map((inc) => {
          const incStart = parseNaive(inc.trigger_time);
          const incEnd = inc.end_time ? parseNaive(inc.end_time) : incStart;
          if (incEnd < startMs || incStart > endMs) return null;
          const left = Math.max(0, (incStart - startMs) / (endMs - startMs)) * 100;
          const right = Math.min(1, (incEnd - startMs) / (endMs - startMs)) * 100;
          const width = Math.max(right - left, 0.3); // min 0.3% visibility
          const colors = INCIDENT_COLORS[inc.type] || INCIDENT_COLORS.TC_FAULT;
          return (
            <div
              key={inc.id}
              title={`${colors.label}: ${inc.trigger_time?.replace(/.*T/, '')} ~ ${inc.end_time?.replace(/.*T/, '') || ''}`}
              style={{
                position: 'absolute', top: 6, height: 8, borderRadius: 2,
                left: `${left}%`, width: `${width}%`,
                background: colors.bg,
                borderLeft: `1px solid ${colors.border}`,
                borderRight: `1px solid ${colors.border}`,
                zIndex: 1,
              }}
            />
          );
        })}

        {/* Progress (filled portion) */}
        <div style={{
          position: 'absolute', top: 8, left: 0, height: 4,
          width: `${pct}%`, background: 'var(--color-primary)', borderRadius: 2,
          zIndex: 2, pointerEvents: 'none',
        }} />

        {/* Thumb */}
        <div style={{
          position: 'absolute', top: 4,
          left: `calc(${pct}% - 6px)`,
          width: 12, height: 12, borderRadius: '50%',
          background: 'var(--color-primary)', border: '2px solid var(--color-text)',
          zIndex: 3, pointerEvents: 'none',
        }} />

        {/* Hidden native range for keyboard/drag support */}
        <input
          type="range"
          min={0}
          max={1000}
          value={Math.round(pct * 10)}
          onChange={handleSlider}
          style={{
            position: 'absolute', top: 0, left: 0,
            width: '100%', height: '100%',
            opacity: 0, cursor: 'pointer', zIndex: 4,
          }}
        />
      </div>

      {/* Speed */}
      <button
        onClick={cycleSpeed}
        style={{
          background: 'var(--color-primary-light)',
          border: '1px solid rgba(59, 130, 246, 0.3)',
          borderRadius: 4,
          color: 'var(--color-primary)',
          fontSize: 11,
          fontWeight: 600,
          padding: '2px 8px',
          cursor: 'pointer',
          minWidth: 40,
          fontFamily: "'SF Mono', 'Consolas', monospace",
        }}
        title="재생 속도 변경"
      >
        ×{SPEEDS[speedIdx]}
      </button>

      {/* Time range labels (extract HH:MM from naive ISO string) */}
      <span style={{ fontSize: 10, color: 'var(--color-text-muted)', minWidth: 40 }}>
        {(timeRange.start.match(/T(\d{2}:\d{2})/) || [])[1] || ''}
      </span>
      <span style={{ fontSize: 10, color: 'var(--color-text-muted)' }}>~</span>
      <span style={{ fontSize: 10, color: 'var(--color-text-muted)', minWidth: 40 }}>
        {(timeRange.end.match(/T(\d{2}:\d{2})/) || [])[1] || ''}
      </span>
    </div>
  );
}

function SliderButton({ onClick, title, highlight, children }) {
  return (
    <button
      onClick={onClick}
      title={title}
      style={{
        background: highlight ? 'var(--color-primary-light)' : 'transparent',
        border: 'none',
        color: highlight ? 'var(--color-primary)' : 'var(--color-text-secondary)',
        cursor: 'pointer',
        padding: 4,
        borderRadius: 4,
        display: 'flex',
        alignItems: 'center',
      }}
    >
      {children}
    </button>
  );
}
