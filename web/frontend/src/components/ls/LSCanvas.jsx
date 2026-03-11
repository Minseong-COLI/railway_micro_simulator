import { useRef, useEffect, useCallback, useMemo } from 'react';
import * as d3 from 'd3';
import useSimulationStore from '../../store/simulationStore';
import useThemeColors from '../../hooks/useThemeColors';

const MARGIN = { top: 40, right: 30, bottom: 20, left: 30 };
const TRACK_HEIGHT = 6;
const TC_GAP = 1;
const TRACK_GAP = 90; // wider gap for incident cards between tracks
const TRAIN_R = 7;

const INC_LABELS = {
  TC_FAULT: '궤도 장애',
  SPEED_RESTRICT: '서행 구간',
  EMERGENCY_STOP: '비상 정차',
};
const INC_COLORS = {
  TC_FAULT: '#fbbf24',
  SPEED_RESTRICT: '#f97316',
  EMERGENCY_STOP: '#ef4444',
};

export default function LSCanvas({ trackLayout, stateAt, selectedTrain, onSelectTrain }) {
  const containerRef = useRef(null);
  const svgRef = useRef(null);
  const trainFilter = useSimulationStore((s) => s.simParams.trainFilter);
  const tc = useThemeColors();

  const C = useMemo(() => ({
    bg: tc.canvasBg,
    trackFree: tc.trackFree,
    trackDown: '#3b82f6',     // semantic - direction color
    trackUp: '#ef4444',        // semantic - direction color
    trackFault: '#fbbf24',     // semantic - incident color
    trackSpeed: '#f97316',     // semantic - incident color
    station: tc.station,
    stationLine: tc.stationLine,
    stationZone: tc.stationZone,
    stationZoneBorder: tc.stationZoneBorder,
    text: tc.text,
    textMuted: tc.textMuted,
    textSecondary: tc.textSecondary,
    border: tc.border,
    surface: tc.surface,
    overlayBg: tc.overlayBg,
    shadow: tc.shadow,
    glow: (color) => `drop-shadow(0 0 4px ${color})`,
  }), [tc]);

  const render = useCallback(() => {
    const container = containerRef.current;
    const svgEl = svgRef.current;
    if (!container || !svgEl || !trackLayout) return;

    const { width, height } = container.getBoundingClientRect();
    if (width < 100 || height < 80) return;

    const svg = d3.select(svgEl).attr('width', width).attr('height', height);
    svg.selectAll('*').remove();

    const usableW = width - MARGIN.left - MARGIN.right;
    const centerY = height / 2;
    const downY = centerY - TRACK_GAP / 2;
    const upY = centerY + TRACK_GAP / 2;

    const downTCs = trackLayout.main_tracks?.DOWN || [];
    const upTCs = trackLayout.main_tracks?.UP || [];
    const stopTCsData = trackLayout.stop_tcs || {};

    // Build name→index lookup
    const downIdx = {};
    downTCs.forEach((tc, i) => { downIdx[tc.lncr_nm] = i; });
    const upIdx = {};
    upTCs.forEach((tc, i) => { upIdx[tc.lncr_nm] = i; });

    // Uniform block width
    const downBlockW = downTCs.length > 0 ? (usableW - (downTCs.length - 1) * TC_GAP) / downTCs.length : 0;
    const upBlockW = upTCs.length > 0 ? (usableW - (upTCs.length - 1) * TC_GAP) / upTCs.length : 0;
    const xByIdx = (idx, blockW) => MARGIN.left + idx * (blockW + TC_GAP);

    // Defs
    const defs = svg.append('defs');
    const hatch = defs.append('pattern')
      .attr('id', 'ls-hatch')
      .attr('patternUnits', 'userSpaceOnUse')
      .attr('width', 5).attr('height', 5)
      .attr('patternTransform', 'rotate(45)');
    hatch.append('line')
      .attr('x1', 0).attr('y1', 0).attr('x2', 0).attr('y2', 5)
      .attr('stroke', C.trackFault).attr('stroke-width', 2);

    const glowFilter = defs.append('filter').attr('id', 'glow');
    glowFilter.append('feGaussianBlur').attr('stdDeviation', '3').attr('result', 'blur');
    const merge = glowFilter.append('feMerge');
    merge.append('feMergeNode').attr('in', 'blur');
    merge.append('feMergeNode').attr('in', 'SourceGraphic');

    const pulseFilter = defs.append('filter').attr('id', 'pulse-glow');
    pulseFilter.append('feGaussianBlur').attr('stdDeviation', '4').attr('result', 'blur');
    const pMerge = pulseFilter.append('feMerge');
    pMerge.append('feMergeNode').attr('in', 'blur');
    pMerge.append('feMergeNode').attr('in', 'SourceGraphic');

    // State lookups
    const occupiedTCs = stateAt?.occupied_tcs || {};
    const faultedSet = new Set(stateAt?.faulted_tcs || []);
    const speedSet = new Set(stateAt?.speed_restricted_tcs || []);
    const trainDirMap = {};
    (stateAt?.trains || []).forEach((t) => { trainDirMap[t.trn_no] = t.direction; });

    function getTrackColor(lncr_nm) {
      if (faultedSet.has(lncr_nm)) return 'url(#ls-hatch)';
      if (speedSet.has(lncr_nm)) return C.trackSpeed;
      const trn = occupiedTCs[lncr_nm];
      if (trn) {
        const dir = trainDirMap[trn];
        return dir === 'UP' ? C.trackUp : C.trackDown;
      }
      return C.trackFree;
    }

    function getTrackGlow(lncr_nm) {
      if (faultedSet.has(lncr_nm)) return C.glow(C.trackFault);
      const trn = occupiedTCs[lncr_nm];
      if (trn) {
        const dir = trainDirMap[trn];
        return C.glow(dir === 'UP' ? C.trackUp : C.trackDown);
      }
      return 'none';
    }

    // === Station zone highlights (using stn_cd matching) ===
    const gZones = svg.append('g').attr('class', 'station-zones');

    (trackLayout.stations || []).forEach((stn) => {
      // Find all TCs belonging to this station by stn_cd
      let zoneX1 = Infinity, zoneX2 = -Infinity;

      downTCs.forEach((tc, i) => {
        if (tc.stn_cd === stn.stn_cd) {
          const x1 = xByIdx(i, downBlockW);
          zoneX1 = Math.min(zoneX1, x1);
          zoneX2 = Math.max(zoneX2, x1 + downBlockW);
        }
      });
      upTCs.forEach((tc, i) => {
        if (tc.stn_cd === stn.stn_cd) {
          const x1 = xByIdx(i, upBlockW);
          zoneX1 = Math.min(zoneX1, x1);
          zoneX2 = Math.max(zoneX2, x1 + upBlockW);
        }
      });

      // Fallback: use distance-based closest TC
      if (zoneX1 === Infinity) {
        let bestI = 0, bestD = Infinity;
        downTCs.forEach((tc, i) => {
          const d = Math.abs(tc.distance_km - stn.distance_km);
          if (d < bestD) { bestD = d; bestI = i; }
        });
        zoneX1 = xByIdx(bestI, downBlockW);
        zoneX2 = zoneX1 + downBlockW;
      }

      const pad = 2;
      const zoneW = zoneX2 - zoneX1 + pad * 2;

      // Zone background spanning from above DOWN to below UP
      gZones.append('rect')
        .attr('x', zoneX1 - pad).attr('y', downY - 22)
        .attr('width', zoneW).attr('height', upY - downY + 44)
        .attr('fill', C.stationZone)
        .attr('stroke', C.stationZoneBorder)
        .attr('stroke-width', 0.5)
        .attr('rx', 4);

      // Station name centered above zone
      const stnCenterX = (zoneX1 + zoneX2) / 2;

      gZones.append('text')
        .attr('x', stnCenterX).attr('y', downY - 26)
        .attr('text-anchor', 'middle')
        .attr('fill', C.station)
        .attr('font-size', '11px').attr('font-weight', '500')
        .text(stn.stn_nm);

      // Distance label below
      gZones.append('text')
        .attr('x', stnCenterX).attr('y', upY + 32)
        .attr('text-anchor', 'middle')
        .attr('fill', C.textMuted).attr('font-size', '9px')
        .text(`${stn.distance_km}km`);
    });

    // === Direction labels ===
    svg.append('text')
      .attr('x', MARGIN.left).attr('y', downY - TRACK_HEIGHT - 8)
      .attr('fill', C.trackDown).attr('font-size', '10px').attr('font-weight', '600')
      .text('DOWN');

    svg.append('text')
      .attr('x', MARGIN.left).attr('y', upY + TRACK_HEIGHT + 16)
      .attr('fill', C.trackUp).attr('font-size', '10px').attr('font-weight', '600')
      .text('UP');

    // === TC blocks ===
    const gTracks = svg.append('g').attr('class', 'tracks');

    function drawTracks(tracks, baseY, blockW) {
      tracks.forEach((tc, i) => {
        const bx = xByIdx(i, blockW);
        const color = getTrackColor(tc.lncr_nm);
        const filter = getTrackGlow(tc.lncr_nm);

        const rect = gTracks.append('rect')
          .attr('x', bx).attr('y', baseY - TRACK_HEIGHT / 2)
          .attr('width', blockW).attr('height', TRACK_HEIGHT)
          .attr('fill', color).attr('rx', 0.5);

        if (filter !== 'none') rect.style('filter', filter);

        if (speedSet.has(tc.lncr_nm)) {
          gTracks.append('rect')
            .attr('x', bx).attr('y', baseY - TRACK_HEIGHT / 2 - 1)
            .attr('width', blockW).attr('height', TRACK_HEIGHT + 2)
            .attr('fill', 'none')
            .attr('stroke', C.trackSpeed)
            .attr('stroke-dasharray', '3,2')
            .attr('stroke-width', 1);
        }
      });
    }

    drawTracks(downTCs, downY, downBlockW);
    drawTracks(upTCs, upY, upBlockW);

    // === Train markers ===
    const gTrains = svg.append('g').attr('class', 'trains');
    const allTrains = stateAt?.trains || [];

    const emergencyTrains = new Set();
    (stateAt?.active_incidents || []).forEach((inc) => {
      if (inc.type === 'EMERGENCY_STOP' && inc.target_train) {
        emergencyTrains.add(inc.target_train);
      }
    });

    const visibleTrains = allTrains.filter((t) => {
      if (t.state === 'COMPLETED') return false;
      if (trainFilter && !trainFilter.includes(t.trn_no)) return false;
      return true;
    });

    visibleTrains.forEach((t) => {
      const isDown = t.direction === 'DOWN';
      const idxMap = isDown ? downIdx : upIdx;
      const blockW = isDown ? downBlockW : upBlockW;
      const tcIdx = idxMap[t.lncr_nm];
      if (tcIdx === undefined) return;

      const x = xByIdx(tcIdx, blockW) + blockW / 2;
      const y = isDown ? downY : upY;
      const dirColor = isDown ? C.trackDown : C.trackUp;
      const isSelected = selectedTrain === t.trn_no;
      const isEmergency = emergencyTrains.has(t.trn_no);
      const isStopped = t.state === 'STOPPED';
      const isStay = t.state === 'STAY';
      const hasIndicator = isStopped || isStay;

      const g = gTrains.append('g')
        .style('cursor', 'pointer')
        .on('click', () => onSelectTrain(isSelected ? null : t.trn_no));

      // Emergency outer ring
      if (isEmergency) {
        g.append('circle')
          .attr('cx', x).attr('cy', y).attr('r', TRAIN_R + 4)
          .attr('fill', 'none').attr('stroke', '#ef4444').attr('stroke-width', 2)
          .style('filter', 'url(#pulse-glow)')
          .append('animate')
          .attr('attributeName', 'opacity')
          .attr('values', '1;0.3;1').attr('dur', '1.5s').attr('repeatCount', 'indefinite');
      }

      // Stopped indicator (yellow rect — dwelling at station)
      if (isStopped) {
        g.append('rect')
          .attr('x', x - TRAIN_R - 4).attr('y', y - TRAIN_R - 4)
          .attr('width', (TRAIN_R + 4) * 2).attr('height', (TRAIN_R + 4) * 2)
          .attr('rx', 3)
          .attr('fill', 'rgba(250, 204, 21, 0.15)')
          .attr('stroke', '#facc15').attr('stroke-width', 2)
          .style('filter', C.glow('#facc15'));
      }

      // STAY indicator (orange octagon-like — blocked by another train)
      if (isStay) {
        const r = TRAIN_R + 5;
        // Diamond shape for STAY
        const pts = `${x},${y-r} ${x+r},${y} ${x},${y+r} ${x-r},${y}`;
        g.append('polygon')
          .attr('points', pts)
          .attr('fill', 'rgba(249, 115, 22, 0.15)')
          .attr('stroke', '#f97316').attr('stroke-width', 2)
          .style('filter', C.glow('#f97316'))
          .append('animate')
          .attr('attributeName', 'opacity')
          .attr('values', '1;0.5;1').attr('dur', '2s').attr('repeatCount', 'indefinite');
      }

      // Selection ring
      if (isSelected) {
        g.append('circle')
          .attr('cx', x).attr('cy', y)
          .attr('r', TRAIN_R + (hasIndicator ? 6 : 3))
          .attr('fill', 'none').attr('stroke', C.station).attr('stroke-width', 1.5);
      }

      // Main circle
      g.append('circle')
        .attr('cx', x).attr('cy', y).attr('r', TRAIN_R)
        .attr('fill', dirColor).style('filter', 'url(#glow)');

      // Train number label
      const labelY = isDown ? y - TRAIN_R - (hasIndicator ? 10 : 6) : y + TRAIN_R + (hasIndicator ? 14 : 12);
      g.append('text')
        .attr('x', x).attr('y', labelY)
        .attr('text-anchor', 'middle')
        .attr('fill', isSelected ? C.station : C.textSecondary)
        .attr('font-size', isSelected ? '10px' : '8px')
        .attr('font-weight', isSelected ? '600' : '400')
        .text(t.trn_no);
    });

    // === Incident cards (between DOWN and UP tracks) ===
    const activeIncidents = stateAt?.active_incidents || [];
    if (activeIncidents.length > 0) {
      const gInc = svg.append('g').attr('class', 'incident-cards');
      const midY = (downY + upY) / 2; // center of gap
      const cardW = 200;
      const cardH = 48;
      const totalCardsW = activeIncidents.length * (cardW + 12) - 12;
      const startX = Math.max(MARGIN.left, (width - totalCardsW) / 2);

      activeIncidents.forEach((inc, idx) => {
        const incType = inc.type || '';
        const label = INC_LABELS[incType] || incType;
        const color = INC_COLORS[incType] || '#94a3b8';

        const cardX = startX + idx * (cardW + 12);
        const cardY = midY - cardH / 2;

        // Find target position for annotation line
        let targetX = null;
        let targetY = null;
        if (incType === 'TC_FAULT' && inc.target_tc) {
          const di = downIdx[inc.target_tc];
          const ui = upIdx[inc.target_tc];
          if (di !== undefined) { targetX = xByIdx(di, downBlockW) + downBlockW / 2; targetY = downY; }
          else if (ui !== undefined) { targetX = xByIdx(ui, upBlockW) + upBlockW / 2; targetY = upY; }
        } else if (incType === 'SPEED_RESTRICT' && inc.target_tcs?.length) {
          const tc = inc.target_tcs[0];
          const di = downIdx[tc];
          const ui = upIdx[tc];
          if (di !== undefined) { targetX = xByIdx(di, downBlockW) + downBlockW / 2; targetY = downY; }
          else if (ui !== undefined) { targetX = xByIdx(ui, upBlockW) + upBlockW / 2; targetY = upY; }
        } else if (incType === 'EMERGENCY_STOP' && inc.target_train) {
          const train = visibleTrains.find((t) => t.trn_no === inc.target_train);
          if (train) {
            const isD = train.direction === 'DOWN';
            const im = isD ? downIdx : upIdx;
            const bw = isD ? downBlockW : upBlockW;
            const ti = im[train.lncr_nm];
            if (ti !== undefined) {
              targetX = xByIdx(ti, bw) + bw / 2;
              targetY = isD ? downY : upY;
            }
          }
        }

        // Annotation line
        if (targetX !== null) {
          gInc.append('line')
            .attr('x1', cardX + cardW / 2).attr('y1', targetY > midY ? cardY + cardH : cardY)
            .attr('x2', targetX).attr('y2', targetY)
            .attr('stroke', color).attr('stroke-width', 1)
            .attr('stroke-dasharray', '4,3').attr('opacity', 0.6);
        }

        // Card background
        gInc.append('rect')
          .attr('x', cardX).attr('y', cardY)
          .attr('width', cardW).attr('height', cardH)
          .attr('fill', C.overlayBg)
          .attr('stroke', color).attr('stroke-width', 1.5)
          .attr('rx', 5);

        // Color accent bar
        gInc.append('rect')
          .attr('x', cardX).attr('y', cardY)
          .attr('width', 4).attr('height', cardH)
          .attr('fill', color)
          .attr('rx', 2);

        // Type icon circle
        gInc.append('circle')
          .attr('cx', cardX + 16).attr('cy', cardY + 15)
          .attr('r', 5).attr('fill', color).attr('opacity', 0.3);
        gInc.append('circle')
          .attr('cx', cardX + 16).attr('cy', cardY + 15)
          .attr('r', 2.5).attr('fill', color);

        // Type label
        gInc.append('text')
          .attr('x', cardX + 26).attr('y', cardY + 18)
          .attr('fill', color).attr('font-size', '11px').attr('font-weight', '600')
          .text(label);

        // Target info
        let targetText = '';
        if (incType === 'TC_FAULT') targetText = `대상: ${inc.target_tc || ''}`;
        else if (incType === 'SPEED_RESTRICT') {
          const tcs = inc.target_tcs || [];
          targetText = `대상: ${tcs.length > 2 ? tcs.slice(0, 2).join(', ') + ` 외 ${tcs.length - 2}` : tcs.join(', ')}`;
        }
        else if (incType === 'EMERGENCY_STOP') targetText = `열차: ${inc.target_train || ''}`;

        const triggerT = (inc.trigger_time || '').replace(/.*T/, '').slice(0, 8);
        const durMin = Math.round((inc.duration_seconds || 0) / 60);

        gInc.append('text')
          .attr('x', cardX + 12).attr('y', cardY + 36)
          .attr('fill', C.textMuted).attr('font-size', '9px')
          .text(`${targetText}  |  ${triggerT} (${durMin}분)`);
      });
    }

  }, [trackLayout, stateAt, selectedTrain, onSelectTrain, trainFilter, C]);

  useEffect(() => { render(); }, [render]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const observer = new ResizeObserver(() => render());
    observer.observe(container);
    return () => observer.disconnect();
  }, [render]);

  return (
    <div ref={containerRef} style={{ width: '100%', height: '100%' }}>
      <svg ref={svgRef} style={{ width: '100%', height: '100%' }} />
    </div>
  );
}
