import { useRef, useEffect, useCallback, useMemo } from 'react';
import * as d3 from 'd3';
import useSimulationStore from '../../store/simulationStore';
import { getDirectionColor, INCIDENT_COLORS } from '../../utils/color';
import useThemeColors from '../../hooks/useThemeColors';

const MARGIN = { top: 30, right: 70, bottom: 30, left: 70 };

export default function TGCanvas({ tgData, selectedTrain, onSelectTrain, onHover, resetZoomRef, xZoomRef, svgRef: externalSvgRef }) {
  const containerRef = useRef(null);
  const svgRef = useRef(null);
  const scalesRef = useRef(null);

  // Persist zoom state across re-renders
  const transformRef = useRef(d3.zoomIdentity);
  const xExtraRef = useRef(1);

  // Refs for values used inside D3 callbacks (avoids stale closures & render deps)
  const selectedTrainRef = useRef(selectedTrain);
  const onSelectTrainRef = useRef(onSelectTrain);
  const onHoverRef = useRef(onHover);
  const trainPathsRef = useRef({}); // { trn: { visible, hit, data } }

  useEffect(() => { selectedTrainRef.current = selectedTrain; }, [selectedTrain]);
  useEffect(() => { onSelectTrainRef.current = onSelectTrain; });
  useEffect(() => { onHoverRef.current = onHover; });

  const tgFilters = useSimulationStore((s) => s.tgFilters);
  const trainFilter = useSimulationStore((s) => s.simParams.trainFilter);
  const tc = useThemeColors();

  // Sync external svgRef
  useEffect(() => {
    if (externalSvgRef) externalSvgRef.current = svgRef.current;
  });

  const timeRange = useMemo(() => {
    if (!tgData?.time_range?.start) return null;
    return {
      start: new Date(tgData.time_range.start),
      end: new Date(tgData.time_range.end),
    };
  }, [tgData]);

  const maxDistance = useMemo(() => {
    if (!tgData?.stations) return 140;
    return Math.max(...tgData.stations.map((s) => s.distance_km), 140);
  }, [tgData]);

  const allPoints = useMemo(() => {
    if (!tgData?.trains) return [];
    const pts = [];
    for (const [trn, data] of Object.entries(tgData.trains)) {
      for (const p of data.points) {
        pts.push({ trn, direction: data.direction, ...p });
      }
    }
    return pts;
  }, [tgData]);

  const isVisible = useCallback(
    (trn) => {
      if (!tgData?.trains[trn]) return false;
      if (trainFilter && !trainFilter.includes(trn)) return false;
      const dir = tgData.trains[trn].direction;
      if (dir === 'DOWN' && !tgFilters.showDown) return false;
      if (dir === 'UP' && !tgFilters.showUp) return false;
      if (tgFilters.hiddenGroups.has(trn)) return false;
      if (tgFilters.searchQuery) {
        return trn.toLowerCase().includes(tgFilters.searchQuery.toLowerCase());
      }
      return true;
    },
    [tgData, tgFilters, trainFilter]
  );

  const isPhysicsVisible = useCallback(
    (trn) => {
      if (!tgData?.trains[trn]) return false;
      if (trainFilter && !trainFilter.includes(trn)) return false;
      const dir = tgData.trains[trn].direction;
      if (dir === 'DOWN' && !tgFilters.showDownPhysics) return false;
      if (dir === 'UP' && !tgFilters.showUpPhysics) return false;
      if (tgFilters.hiddenGroups.has(trn)) return false;
      if (tgFilters.searchQuery) {
        return trn.toLowerCase().includes(tgFilters.searchQuery.toLowerCase());
      }
      return true;
    },
    [tgData, tgFilters, trainFilter]
  );

  const isActualVisible = useCallback(
    (trn) => {
      if (!tgData?.trains[trn]) return false;
      if (!tgFilters.showActual) return false;
      if (trainFilter && !trainFilter.includes(trn)) return false;
      if (tgFilters.hiddenGroups.has(trn)) return false;
      if (tgFilters.searchQuery) {
        return trn.toLowerCase().includes(tgFilters.searchQuery.toLowerCase());
      }
      return true;
    },
    [tgData, tgFilters, trainFilter]
  );

  // ────── Full render (NO selectedTrain dependency) ──────
  const render = useCallback(() => {
    const container = containerRef.current;
    const svgEl = svgRef.current;
    if (!container || !svgEl || !tgData || !timeRange) return;

    const { width, height } = container.getBoundingClientRect();
    if (width < 100 || height < 100) return;

    const svg = d3.select(svgEl).attr('width', width).attr('height', height);

    const xBase = d3
      .scaleTime()
      .domain([timeRange.start, timeRange.end])
      .range([MARGIN.left, width - MARGIN.right]);

    const yBase = d3
      .scaleLinear()
      .domain([0, maxDistance])
      .range([MARGIN.top, height - MARGIN.bottom]);

    scalesRef.current = { xBase, yBase, x: xBase.copy(), y: yBase.copy() };

    svg.selectAll('*').remove();

    // Defs
    const defs = svg.append('defs');
    defs.append('clipPath').attr('id', 'chart-clip')
      .append('rect')
      .attr('x', MARGIN.left).attr('y', MARGIN.top)
      .attr('width', width - MARGIN.left - MARGIN.right)
      .attr('height', height - MARGIN.top - MARGIN.bottom);

    const hatch = defs.append('pattern')
      .attr('id', 'hatch')
      .attr('patternUnits', 'userSpaceOnUse')
      .attr('width', 6).attr('height', 6);
    hatch.append('line').attr('x1', 0).attr('y1', 0).attr('x2', 6).attr('y2', 6)
      .attr('stroke', '#fbbf24').attr('stroke-width', 1);

    // Groups
    const gAxisX = svg.append('g').attr('class', 'axis-x');
    const gAxisY = svg.append('g').attr('class', 'axis-y');
    const gStations = svg.append('g').attr('class', 'station-lines').attr('clip-path', 'url(#chart-clip)');
    const gIncidents = svg.append('g').attr('class', 'incident-overlay').attr('clip-path', 'url(#chart-clip)');
    const gSchedule = svg.append('g').attr('class', 'schedule-lines').attr('clip-path', 'url(#chart-clip)');
    const gTrainHit = svg.append('g').attr('class', 'train-hit').attr('clip-path', 'url(#chart-clip)');
    const gTrains = svg.append('g').attr('class', 'train-lines').attr('clip-path', 'url(#chart-clip)');
    const gStationLabels = svg.append('g').attr('class', 'station-labels');
    const gHover = svg.append('g').attr('class', 'hover-layer');

    let hoveredTrn = null;

    function draw(x, y) {
      scalesRef.current.x = x;
      scalesRef.current.y = y;

      const sel = selectedTrainRef.current;

      // X axis
      gAxisX.selectAll('*').remove();
      gAxisX.append('g')
        .attr('transform', `translate(0,${MARGIN.top})`)
        .call(d3.axisTop(x).ticks(d3.timeHour.every(1)).tickFormat(d3.timeFormat('%H:%M')))
        .selectAll('text').style('font-size', '11px');
      gAxisX.append('g')
        .attr('transform', `translate(0,${height - MARGIN.bottom})`)
        .call(d3.axisBottom(x).ticks(d3.timeHour.every(1)).tickFormat(d3.timeFormat('%H:%M')))
        .selectAll('text').style('font-size', '11px');

      // Y axis
      gAxisY.selectAll('*').remove();
      gAxisY.append('g')
        .attr('transform', `translate(${MARGIN.left},0)`)
        .call(d3.axisLeft(y).ticks(10).tickFormat((d) => `${d} km`))
        .selectAll('text').style('font-size', '11px');

      // Station lines + labels
      gStations.selectAll('*').remove();
      gStationLabels.selectAll('*').remove();
      if (tgData.stations) {
        tgData.stations.forEach((stn) => {
          const yPos = y(stn.distance_km);
          gStations.append('line')
            .attr('x1', MARGIN.left).attr('x2', width - MARGIN.right)
            .attr('y1', yPos).attr('y2', yPos)
            .attr('stroke', tc.grid).attr('stroke-width', 0.5).attr('opacity', 0.5);
          gStationLabels.append('text')
            .attr('x', MARGIN.left - 4).attr('y', yPos).attr('dy', '-4')
            .attr('text-anchor', 'end').attr('fill', tc.textMuted)
            .style('font-size', '10px').text(stn.stn_nm);
          const rightX = width - MARGIN.right + 4;
          gStationLabels.append('rect')
            .attr('x', rightX - 2).attr('y', yPos - 8)
            .attr('width', MARGIN.right - 8).attr('height', 14).attr('rx', 3)
            .attr('fill', tc.canvasBg).attr('opacity', 0.85);
          gStationLabels.append('text')
            .attr('x', rightX).attr('y', yPos).attr('dy', '3')
            .attr('text-anchor', 'start').attr('fill', tc.text)
            .style('font-size', '10px').style('font-weight', '500').text(stn.stn_nm);
        });
      }

      // Incidents
      gIncidents.selectAll('*').remove();
      if (tgFilters.showIncidents && tgData.incidents) {
        const INCIDENT_LABELS = { TC_FAULT: '궤도장애', SPEED_RESTRICT: '서행운전', EMERGENCY_STOP: '비상정차' };
        const incHover = (inc, rect) => {
          rect
            .on('mouseenter', (event) => {
              const [mx, my] = d3.pointer(event, svgEl);
              onHoverRef.current({
                isIncident: true, type: inc.type,
                label: INCIDENT_LABELS[inc.type] || inc.type,
                description: inc.description || '',
                target_train: inc.target_train, target_tc: inc.target_tc,
                target_tcs: inc.target_tcs, trigger_time: inc.trigger_time,
                end_time: inc.end_time, x: mx, y: my,
              });
            })
            .on('mouseleave', () => onHoverRef.current(null));
        };
        tgData.incidents.forEach((inc) => {
          if (!inc.trigger_time || !inc.end_time) return;
          const x1 = x(new Date(inc.trigger_time));
          const x2 = x(new Date(inc.end_time));
          const w = Math.max(x2 - x1, 2);
          if (inc.type === 'TC_FAULT' && inc.target_distance_km != null) {
            const r = gIncidents.append('rect')
              .attr('x', x1).attr('y', y(inc.target_distance_km) - 4)
              .attr('width', w).attr('height', 8)
              .attr('fill', INCIDENT_COLORS.TC_FAULT).attr('opacity', 0.5).style('cursor', 'pointer');
            incHover(inc, r);
          }
          if (inc.type === 'SPEED_RESTRICT' && inc.distance_range_km) {
            const y1v = y(inc.distance_range_km[0]);
            const y2v = y(inc.distance_range_km[1]);
            const r = gIncidents.append('rect')
              .attr('x', x1).attr('y', Math.min(y1v, y2v))
              .attr('width', w).attr('height', Math.abs(y2v - y1v) || 6)
              .attr('fill', INCIDENT_COLORS.SPEED_RESTRICT).attr('opacity', 0.2)
              .attr('stroke', INCIDENT_COLORS.SPEED_RESTRICT).attr('stroke-dasharray', '4,2')
              .style('cursor', 'pointer');
            incHover(inc, r);
          }
          if (inc.type === 'EMERGENCY_STOP') {
            const r = gIncidents.append('rect')
              .attr('x', x1).attr('y', MARGIN.top)
              .attr('width', w).attr('height', height - MARGIN.top - MARGIN.bottom)
              .attr('fill', INCIDENT_COLORS.EMERGENCY_STOP).attr('opacity', 0.08).style('cursor', 'pointer');
            incHover(inc, r);
          }
        });
      }

      // Schedule lines
      gSchedule.selectAll('*').remove();
      if (tgFilters.showSchedule && tgData.schedule_lines) {
        const schLine = d3.line().x((d) => x(new Date(d.time))).y((d) => y(d.distance_km));
        const trainKeys = Object.keys(tgData.trains || {});
        Object.entries(tgData.schedule_lines).forEach(([trn, pts]) => {
          if (!trainKeys.includes(trn)) return;
          gSchedule.append('path').datum(pts).attr('d', schLine)
            .attr('fill', 'none').attr('stroke', tc.scheduleLine)
            .attr('stroke-width', 1.5).attr('stroke-dasharray', '6,3')
            .attr('opacity', 0.7).style('pointer-events', 'none');
        });
      }

      // Train lines
      const line = d3.line().x((d) => x(new Date(d.time))).y((d) => y(d.distance_km));
      gTrainHit.selectAll('*').remove();
      gTrains.selectAll('*').remove();
      const newPaths = {};

      Object.entries(tgData.trains).forEach(([trn, data]) => {
        const visible = isVisible(trn);
        const isSelected = sel === trn;
        const dimmed = sel && !isSelected;

        let hitPath = null;
        if (visible) {
          hitPath = gTrainHit.append('path')
            .datum(data.points).attr('d', line)
            .attr('fill', 'none').attr('stroke', 'transparent').attr('stroke-width', 12)
            .style('cursor', 'pointer')
            .on('click', () => {
              const cur = selectedTrainRef.current;
              onSelectTrainRef.current(cur === trn ? null : trn);
            });
        }

        const visPath = gTrains.append('path')
          .datum(data.points).attr('d', line)
          .attr('fill', 'none')
          .attr('stroke', getDirectionColor(data.direction))
          .attr('stroke-width', isSelected ? 3 : 1.5)
          .attr('opacity', !visible ? 0 : dimmed ? 0.12 : 1)
          .style('pointer-events', 'none');

        newPaths[trn] = { visible: visPath, hit: hitPath, isVisible: visible };

        // Physics line
        const physVisible = isPhysicsVisible(trn);
        if (data.physics_points && data.physics_points.length > 0) {
          gTrains.append('path')
            .datum(data.physics_points).attr('d', line)
            .attr('fill', 'none')
            .attr('stroke', getDirectionColor(data.direction))
            .attr('stroke-width', 1.2)
            .attr('opacity', !physVisible ? 0 : dimmed ? 0.08 : 0.6)
            .style('pointer-events', 'none');
        }

        // Actual line
        const actualVisible = isActualVisible(trn);
        if (data.actual_points && data.actual_points.length > 0) {
          gTrains.append('path')
            .datum(data.actual_points).attr('d', line)
            .attr('fill', 'none')
            .attr('stroke', '#fbbf24') // Yellow
            .attr('stroke-width', 2)
            .attr('opacity', !actualVisible ? 0 : dimmed ? 0.15 : 1)
            .style('pointer-events', 'none');
        }
      });
      trainPathsRef.current = newPaths;

      // Hover ring
      gHover.selectAll('*').remove();
      const hoverRing = gHover.append('circle')
        .attr('r', 3.5).attr('fill', 'none')
        .attr('stroke', tc.text).attr('stroke-width', 1.5)
        .style('display', 'none').style('pointer-events', 'none');

      // Voronoi hover
      const visiblePts = allPoints.filter((p) => isVisible(p.trn));
      if (visiblePts.length > 0) {
        const delaunay = d3.Delaunay.from(
          visiblePts,
          (d) => x(new Date(d.time)),
          (d) => y(d.distance_km)
        );

        function setHoveredTrain(trn) {
          if (trn === hoveredTrn) return;
          const paths = trainPathsRef.current;
          if (hoveredTrn && paths[hoveredTrn]) {
            const isSel = selectedTrainRef.current === hoveredTrn;
            paths[hoveredTrn].visible.attr('stroke-width', isSel ? 3 : 1.5);
          }
          if (trn && paths[trn]) {
            const isSel = selectedTrainRef.current === trn;
            paths[trn].visible.attr('stroke-width', isSel ? 3.5 : 2.5);
          }
          hoveredTrn = trn;
        }

        svg.on('mousemove.hover', (event) => {
          const [mx, my] = d3.pointer(event);
          if (mx < MARGIN.left || mx > width - MARGIN.right || my < MARGIN.top || my > height - MARGIN.bottom) {
            hoverRing.style('display', 'none');
            setHoveredTrain(null);
            onHoverRef.current(null);
            return;
          }
          const idx = delaunay.find(mx, my);
          const pt = visiblePts[idx];
          if (!pt) return;
          const px = x(new Date(pt.time));
          const py = y(pt.distance_km);
          if (Math.hypot(mx - px, my - py) > 25) {
            hoverRing.style('display', 'none');
            setHoveredTrain(null);
            onHoverRef.current(null);
            return;
          }
          hoverRing.attr('cx', px).attr('cy', py).style('display', null);
          setHoveredTrain(pt.trn);
          onHoverRef.current({
            trn: pt.trn, direction: pt.direction,
            time: pt.time, distance_km: pt.distance_km,
            lncr_nm: pt.lncr_nm, x: px, y: py,
          });
        });

        svg.on('mouseleave.hover', () => {
          hoverRing.style('display', 'none');
          setHoveredTrain(null);
          onHoverRef.current(null);
        });
      }
    }

    // Zoom
    function applyZoom(transform) {
      transformRef.current = transform;
      const xExtra = xExtraRef.current;
      const baseX = transform.rescaleX(xBase);
      const rescaledY = transform.rescaleY(yBase);

      if (xExtra !== 1) {
        const [d0, d1] = baseX.domain();
        const mid = (d0.getTime() + d1.getTime()) / 2;
        const halfSpan = (d1.getTime() - d0.getTime()) / 2 / xExtra;
        draw(baseX.copy().domain([new Date(mid - halfSpan), new Date(mid + halfSpan)]), rescaledY);
      } else {
        draw(baseX, rescaledY);
      }
    }

    const zoom = d3.zoom()
      .scaleExtent([0.5, 30])
      .filter((event) => event.type !== 'dblclick')
      .on('zoom', (event) => {
        const xExtra = xExtraRef.current;
        if (xExtra > 1 && event.sourceEvent?.type === 'mousemove') {
          const prev = transformRef.current;
          const dampened = d3.zoomIdentity
            .translate(prev.x + (event.transform.x - prev.x) / (xExtra * xExtra), prev.y + (event.transform.y - prev.y))
            .scale(event.transform.k);
          svg.property('__zoom', dampened);
          applyZoom(dampened);
        } else {
          applyZoom(event.transform);
        }
      });

    svg.call(zoom);

    // Restore stored zoom
    svg.call(zoom.transform, transformRef.current);

    if (resetZoomRef) {
      resetZoomRef.current = () => {
        xExtraRef.current = 1;
        transformRef.current = d3.zoomIdentity;
        svg.transition().duration(300).call(zoom.transform, d3.zoomIdentity);
      };
    }
    if (xZoomRef) {
      xZoomRef.current = (factor) => {
        xExtraRef.current = Math.max(0.2, Math.min(20, xExtraRef.current * factor));
        applyZoom(transformRef.current);
      };
    }
  }, [tgData, timeRange, maxDistance, allPoints, tgFilters, isVisible, resetZoomRef, tc]);
  // ↑ NOTE: selectedTrain, onSelectTrain, onHover are NOT in deps (accessed via refs)

  // ────── Lightweight update: only train line styles (no SVG re-render) ──────
  useEffect(() => {
    const paths = trainPathsRef.current;
    const sel = selectedTrain;
    Object.entries(paths).forEach(([trn, ref]) => {
      if (!ref.visible) return;
      const isSelected = sel === trn;
      const dimmed = sel && !isSelected;
      ref.visible
        .attr('stroke-width', isSelected ? 3 : 1.5)
        .attr('opacity', !ref.isVisible ? 0 : dimmed ? 0.12 : 1);
    });
  }, [selectedTrain]);

  useEffect(() => { render(); }, [render]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const observer = new ResizeObserver(() => render());
    observer.observe(container);
    return () => observer.disconnect();
  }, [render]);

  useEffect(() => {
    const handler = (e) => { if (e.key === 'Escape') onSelectTrainRef.current(null); };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, []);

  return (
    <div ref={containerRef} style={{ width: '100%', height: '100%', position: 'relative' }}>
      <svg ref={svgRef} style={{ width: '100%', height: '100%' }} />
    </div>
  );
}
