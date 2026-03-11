import { useRef, useEffect, useMemo } from 'react';
import * as d3 from 'd3';
import useThemeColors from '../../hooks/useThemeColors';
import { getDirectionColor } from '../../utils/color';

/**
 * Speed-time chart + planned vs actual delay chart for a selected train.
 * Rendered in the left half of the TG bottom bar.
 */
export default function TrainAnalysisPanel({ tgData, trainNo }) {
  const tc = useThemeColors();
  const trainData = tgData?.trains?.[trainNo];
  if (!trainData) return null;

  const { direction, points, stops } = trainData;
  const color = getDirectionColor(direction);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
      {/* Header */}
      <div style={{
        padding: '6px 12px',
        borderBottom: `1px solid var(--color-border-light)`,
        display: 'flex', alignItems: 'center', gap: 8,
        fontSize: 12, fontWeight: 600, flexShrink: 0,
      }}>
        <span style={{ color }}>{trainNo}</span>
        <span className="badge badge-neutral" style={{ fontSize: 10 }}>
          {direction === 'DOWN' ? '하행' : '상행'}
        </span>
      </div>

      {/* Charts */}
      <div style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column' }}>
        <div style={{ flex: 1, minHeight: 120 }}>
          <SpeedChart points={points} color={color} tc={tc} />
        </div>
        {stops && stops.length > 0 && (
          <div style={{ flexShrink: 0, borderTop: '1px solid var(--color-border-light)' }}>
            <DelayChart
              stops={stops}
              scheduleLines={tgData.schedule_lines?.[trainNo]}
              stations={tgData.stations}
              color={color}
              tc={tc}
            />
          </div>
        )}
      </div>
    </div>
  );
}

/* ─── Speed-Time Chart ─── */
function SpeedChart({ points, color, tc }) {
  const svgRef = useRef(null);

  const speeds = useMemo(() => {
    if (!points || points.length < 2) return [];

    // 1) Raw speed — dwell segments emit start+end zero points
    const raw = [];
    for (let i = 1; i < points.length; i++) {
      const t0 = new Date(points[i - 1].time).getTime();
      const t1 = new Date(points[i].time).getTime();
      const dt = (t1 - t0) / 1000;
      const dd = Math.abs(points[i].distance_km - points[i - 1].distance_km);
      const speed = dt > 0 ? (dd / dt) * 3600 : 0;

      if (speed < 1 && dt > 3) {
        raw.push({ time: new Date(t0), speed: 0, isZero: true });
        raw.push({ time: new Date(t1), speed: 0, isZero: true });
      } else {
        raw.push({ time: new Date(t1), speed, isZero: speed < 1 });
      }
    }

    // 2) Median filter (window=7) — skip zero segments
    const MED_W = 7;
    const halfM = Math.floor(MED_W / 2);
    const afterMedian = raw.map((d, i) => {
      if (d.isZero) return { ...d, speed: 0 };
      const win = [];
      for (let j = i - halfM; j <= i + halfM; j++) {
        if (j >= 0 && j < raw.length && !raw[j].isZero) win.push(raw[j].speed);
      }
      win.sort((a, b) => a - b);
      return { ...d, speed: win.length > 0 ? win[Math.floor(win.length / 2)] : d.speed };
    });

    // 3) Moving average (window=7) — skip zero segments
    const AVG_W = 7;
    const halfA = Math.floor(AVG_W / 2);
    return afterMedian.map((d, i) => {
      if (d.isZero) return { ...d, speed: 0 };
      let sum = 0, cnt = 0;
      for (let j = i - halfA; j <= i + halfA; j++) {
        if (j >= 0 && j < afterMedian.length && !afterMedian[j].isZero) {
          sum += afterMedian[j].speed;
          cnt++;
        }
      }
      return { ...d, speed: Math.round((cnt > 0 ? sum / cnt : d.speed) * 10) / 10 };
    });
  }, [points]);

  useEffect(() => {
    if (!svgRef.current || speeds.length === 0) return;

    const container = svgRef.current.parentElement;
    const width = container.clientWidth;
    const height = container.clientHeight;
    const M = { top: 20, right: 12, bottom: 24, left: 40 };

    const svg = d3.select(svgRef.current);
    svg.selectAll('*').remove();
    svg.attr('width', width).attr('height', height);

    const x = d3.scaleTime()
      .domain(d3.extent(speeds, (d) => d.time))
      .range([M.left, width - M.right]);

    const maxSpeed = d3.max(speeds, (d) => d.speed) || 300;
    const y = d3.scaleLinear()
      .domain([0, maxSpeed * 1.1])
      .range([height - M.bottom, M.top]);

    // Grid
    svg.append('g')
      .attr('transform', `translate(0,${height - M.bottom})`)
      .call(d3.axisBottom(x).ticks(6).tickFormat(d3.timeFormat('%H:%M')))
      .call((g) => g.select('.domain').attr('stroke', tc.axisLine))
      .call((g) => g.selectAll('.tick line').attr('stroke', tc.grid))
      .call((g) => g.selectAll('.tick text').attr('fill', tc.textMuted).attr('font-size', 9));

    svg.append('g')
      .attr('transform', `translate(${M.left},0)`)
      .call(d3.axisLeft(y).ticks(4).tickFormat((d) => `${d}`))
      .call((g) => g.select('.domain').attr('stroke', tc.axisLine))
      .call((g) => g.selectAll('.tick line')
        .clone().attr('x2', width - M.left - M.right).attr('stroke', tc.grid).attr('stroke-opacity', 0.3))
      .call((g) => g.selectAll('.tick text').attr('fill', tc.textMuted).attr('font-size', 9));

    // Y-axis label
    svg.append('text')
      .attr('x', M.left + 2).attr('y', M.top - 6)
      .attr('fill', tc.textMuted).attr('font-size', 9)
      .text('km/h');

    // STAY/dwell zones (speed ≈ 0)
    let zoneStart = null;
    speeds.forEach((d, i) => {
      if (d.isZero && !zoneStart) zoneStart = d.time;
      if ((!d.isZero || i === speeds.length - 1) && zoneStart) {
        svg.append('rect')
          .attr('x', x(zoneStart)).attr('y', M.top)
          .attr('width', Math.max(2, x(d.time) - x(zoneStart)))
          .attr('height', height - M.top - M.bottom)
          .attr('fill', '#f97316').attr('opacity', 0.08);
        zoneStart = null;
      }
    });

    // Build running segments with realistic decel/accel ramps
    const RAMP_MS = 60000; // 60-second ramp zone
    const segments = [];
    let seg = [];

    for (let i = 0; i < speeds.length; i++) {
      const d = speeds[i];
      if (d.isZero) {
        if (seg.length > 0) {
          // --- Deceleration into stop ---
          // Trim data points within RAMP_MS of dwell start, then replace with smooth curve
          const dwellStart = d.time.getTime();
          const rampCutoff = dwellStart - RAMP_MS;

          // Pop points that fall within the ramp zone
          while (seg.length > 1 && seg[seg.length - 1].time.getTime() > rampCutoff) {
            seg.pop();
          }

          const peak = seg[seg.length - 1];
          const peakSpeed = peak.speed;
          const peakTime = peak.time.getTime();
          const rampDur = dwellStart - peakTime;

          if (peakSpeed > 3 && rampDur > 1000) {
            // Quadratic decel: v * (1 - frac)²
            for (const frac of [0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 0.92]) {
              seg.push({
                time: new Date(peakTime + frac * rampDur),
                speed: Math.round(peakSpeed * Math.pow(1 - frac, 2) * 10) / 10,
              });
            }
          }
          seg.push({ time: new Date(dwellStart), speed: 0 });
          segments.push(seg);
          seg = [];
        }
      } else {
        if (seg.length === 0) {
          // --- Acceleration out of stop ---
          let dwellEnd = d.time;
          for (let j = i - 1; j >= 0; j--) {
            if (speeds[j].isZero) { dwellEnd = speeds[j].time; break; }
          }
          seg.push({ time: dwellEnd, speed: 0 });

          // Find target speed: max of next few running points
          let targetSpeed = d.speed;
          const rampLimit = dwellEnd.getTime() + RAMP_MS;
          for (let j = i; j < Math.min(i + 8, speeds.length); j++) {
            if (!speeds[j].isZero && speeds[j].time.getTime() <= rampLimit) {
              targetSpeed = Math.max(targetSpeed, speeds[j].speed);
            }
          }

          const dwellEndMs = dwellEnd.getTime();
          const firstDataTime = d.time.getTime();
          const accelDur = firstDataTime - dwellEndMs;

          if (targetSpeed > 3 && accelDur > 1000) {
            // Quadratic accel: v * frac²
            for (const frac of [0.08, 0.2, 0.35, 0.5, 0.65, 0.8, 0.9]) {
              const t = dwellEndMs + frac * accelDur;
              if (t < firstDataTime) {
                seg.push({
                  time: new Date(t),
                  speed: Math.round(targetSpeed * Math.pow(frac, 2) * 10) / 10,
                });
              }
            }
          }

          // Skip original running points that overlap with accel ramp
          const accelEnd = dwellEndMs + RAMP_MS;
          while (i < speeds.length && !speeds[i].isZero && speeds[i].time.getTime() < accelEnd) {
            i++;
          }
          // Step back one so the loop's i++ lands on the first point after ramp
          if (i < speeds.length && !speeds[i].isZero) {
            seg.push(speeds[i]);
          }
          continue;
        }
        seg.push(d);
      }
    }
    if (seg.length > 0) segments.push(seg);

    // Draw each running segment separately
    const line = d3.line()
      .x((d) => x(d.time))
      .y((d) => y(d.speed))
      .curve(d3.curveMonotoneX);

    const area = d3.area()
      .x((d) => x(d.time))
      .y0(height - M.bottom)
      .y1((d) => y(d.speed))
      .curve(d3.curveMonotoneX);

    segments.forEach((segData) => {
      if (segData.length < 2) return;
      svg.append('path')
        .datum(segData).attr('d', area)
        .attr('fill', color).attr('opacity', 0.1);
      svg.append('path')
        .datum(segData).attr('d', line)
        .attr('fill', 'none').attr('stroke', color).attr('stroke-width', 1.5);
    });

    // Title
    svg.append('text')
      .attr('x', width / 2).attr('y', M.top - 6)
      .attr('text-anchor', 'middle')
      .attr('fill', tc.textSecondary).attr('font-size', 10).attr('font-weight', 500)
      .text('속도 프로파일');

  }, [speeds, tc, color]);

  if (speeds.length === 0) {
    return (
      <div style={{ padding: 12, fontSize: 11, color: 'var(--color-text-muted)' }}>
        속도 데이터 부족
      </div>
    );
  }

  return (
    <div style={{ width: '100%', height: '100%' }}>
      <svg ref={svgRef} style={{ display: 'block', width: '100%', height: '100%' }} />
    </div>
  );
}

/* ─── Delay Chart (Planned vs Actual — Arrival + Departure) ─── */
function DelayChart({ stops, scheduleLines, stations, color, tc }) {
  const delays = useMemo(() => {
    if (!stops || !scheduleLines || scheduleLines.length < 2 || !stations) return [];

    const stnDist = {};
    stations.forEach((s) => { stnDist[s.stn_nm] = s.distance_km; });

    // Sort schedule by TIME to distinguish arrival vs departure at same distance
    const schedByTime = [...scheduleLines].sort(
      (a, b) => new Date(a.time) - new Date(b.time)
    );

    return stops.map((stop) => {
      const dist = stnDist[stop.stn_nm];
      if (dist === undefined) return null;

      // Find all schedule crossings at this station distance
      let plannedArr = null;
      let plannedDep = null;

      for (let i = 1; i < schedByTime.length; i++) {
        const prev = schedByTime[i - 1];
        const curr = schedByTime[i];
        const d0 = prev.distance_km;
        const d1 = curr.distance_km;

        if ((d0 <= dist && dist <= d1) || (d1 <= dist && dist <= d0)) {
          const range = d1 - d0;
          const frac = range !== 0 ? (dist - d0) / range : 0;
          const pt = new Date(prev.time).getTime();
          const ct = new Date(curr.time).getTime();
          const interpolated = new Date(pt + frac * (ct - pt));

          if (!plannedArr) plannedArr = interpolated;
          plannedDep = interpolated; // last match = departure
        }
      }

      if (!plannedArr) return null;

      const actualArr = new Date(stop.arrival);
      const arrDelay = Math.round((actualArr - plannedArr) / 1000);

      let depDelay = null;
      if (stop.departure && plannedDep && plannedDep.getTime() !== plannedArr.getTime()) {
        const actualDep = new Date(stop.departure);
        depDelay = Math.round((actualDep - plannedDep) / 1000);
      }

      return { stn_nm: stop.stn_nm, arrDelay, depDelay };
    }).filter(Boolean);
  }, [stops, scheduleLines, stations]);

  if (delays.length === 0) {
    return (
      <div style={{ padding: '8px 12px', fontSize: 11, color: 'var(--color-text-muted)' }}>
        지연 비교 데이터 없음
      </div>
    );
  }

  const allVals = delays.flatMap((d) => {
    const v = [Math.abs(d.arrDelay)];
    if (d.depDelay !== null) v.push(Math.abs(d.depDelay));
    return v;
  });
  const maxDelay = Math.max(1, ...allVals);
  const barScale = 60 / maxDelay;

  const delayColor = (sec) => {
    if (sec < 0) return 'var(--color-info)';
    const a = Math.abs(sec);
    if (a > 180) return 'var(--color-danger)';
    if (a > 60) return 'var(--color-warning)';
    return 'var(--color-success)';
  };

  return (
    <div style={{ padding: '6px 12px 8px' }}>
      <div style={{ fontSize: 10, fontWeight: 500, color: 'var(--color-text-secondary)', marginBottom: 4 }}>
        역 지연 (계획 대비)
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
        {delays.map((d) => (
          <div key={d.stn_nm} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 10 }}>
            <span style={{ width: 48, textAlign: 'right', color: 'var(--color-text-secondary)', flexShrink: 0 }}>
              {d.stn_nm}
            </span>
            <div style={{ flex: 1, display: 'flex', alignItems: 'center', gap: 12 }}>
              {/* Arrival */}
              <DelayBar label="착" sec={d.arrDelay} barScale={barScale} colorFn={delayColor} />
              {/* Departure */}
              {d.depDelay !== null && (
                <DelayBar label="발" sec={d.depDelay} barScale={barScale} colorFn={delayColor} />
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function DelayBar({ label, sec, barScale, colorFn }) {
  const c = colorFn(sec);
  const barW = Math.max(2, Math.abs(sec) * barScale);
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 3 }}>
      <span style={{ fontSize: 9, color: 'var(--color-text-secondary)', fontWeight: 600, width: 12 }}>{label}</span>
      <div style={{
        width: barW, height: 8, borderRadius: 2,
        background: c, opacity: 0.7,
      }} />
      <span className="mono" style={{ fontSize: 9, color: c, fontWeight: 600 }}>
        {sec < 0 ? '' : '+'}{sec}초
      </span>
    </div>
  );
}
