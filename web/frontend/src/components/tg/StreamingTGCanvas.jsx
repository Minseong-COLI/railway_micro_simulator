import { useRef, useEffect } from 'react';
import * as d3 from 'd3';
import { getDirectionColor } from '../../utils/color';

const MARGIN = { top: 30, right: 60, bottom: 30, left: 60 };

/**
 * Lightweight TG canvas for real-time streaming visualization.
 * Renders accumulating train paths from WebSocket data.
 *
 * Props:
 *   streamingTG: { trn_no: [{time, distance_km}], ... }
 */
export default function StreamingTGCanvas({ streamingTG }) {
  const containerRef = useRef(null);
  const svgRef = useRef(null);

  useEffect(() => {
    const container = containerRef.current;
    const svgEl = svgRef.current;
    if (!container || !svgEl || !streamingTG) return;

    const { width, height } = container.getBoundingClientRect();
    if (width < 100 || height < 100) return;

    const svg = d3.select(svgEl).attr('width', width).attr('height', height);
    svg.selectAll('*').remove();

    // Collect all points for domain calculation
    const allTimes = [];
    let maxDist = 0;
    const entries = Object.entries(streamingTG);

    for (const [, pts] of entries) {
      for (const p of pts) {
        allTimes.push(new Date(p.time));
        if (p.distance_km > maxDist) maxDist = p.distance_km;
      }
    }

    if (allTimes.length === 0) return;

    maxDist = Math.max(maxDist, 10);

    const xDomain = d3.extent(allTimes);
    const x = d3.scaleTime().domain(xDomain).range([MARGIN.left, width - MARGIN.right]);
    const y = d3.scaleLinear().domain([0, maxDist]).range([MARGIN.top, height - MARGIN.bottom]);

    // Clip path
    svg.append('defs').append('clipPath').attr('id', 'stream-clip')
      .append('rect')
      .attr('x', MARGIN.left).attr('y', MARGIN.top)
      .attr('width', width - MARGIN.left - MARGIN.right)
      .attr('height', height - MARGIN.top - MARGIN.bottom);

    // Axes
    svg.append('g')
      .attr('transform', `translate(0,${height - MARGIN.bottom})`)
      .call(d3.axisBottom(x).ticks(d3.timeHour.every(1)).tickFormat(d3.timeFormat('%H:%M')))
      .selectAll('text').style('font-size', '10px');

    svg.append('g')
      .attr('transform', `translate(${MARGIN.left},0)`)
      .call(d3.axisLeft(y).ticks(10).tickFormat((d) => `${d} km`))
      .selectAll('text').style('font-size', '10px');

    // Train lines
    const g = svg.append('g').attr('clip-path', 'url(#stream-clip)');
    const line = d3.line()
      .x((d) => x(new Date(d.time)))
      .y((d) => y(d.distance_km));

    // Determine direction by first digit of train number (odd=DOWN, even=UP, or by trend)
    for (const [trn, pts] of entries) {
      if (pts.length < 2) continue;
      // Guess direction: if distance generally increases, DOWN; else UP
      const dir = pts[pts.length - 1].distance_km >= pts[0].distance_km ? 'DOWN' : 'UP';
      g.append('path')
        .datum(pts)
        .attr('d', line)
        .attr('fill', 'none')
        .attr('stroke', getDirectionColor(dir))
        .attr('stroke-width', 1)
        .attr('opacity', 0.7);
    }

    // Title
    svg.append('text')
      .attr('x', width / 2).attr('y', 16)
      .attr('text-anchor', 'middle')
      .style('font-size', '12px')
      .style('fill', 'var(--text-secondary)')
      .text(`실시간 TG — ${entries.length}편 열차`);

  }, [streamingTG]);

  return (
    <div ref={containerRef} style={{ width: '100%', height: '100%' }}>
      <svg ref={svgRef} style={{ width: '100%', height: '100%' }} />
    </div>
  );
}
