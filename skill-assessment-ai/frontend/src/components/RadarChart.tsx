import { useEffect, useRef } from 'react';
import * as d3 from 'd3';
import type { SkillAssessment, SkillGap } from '@/types';

interface RadarChartProps {
  skills: SkillAssessment[];
  gaps: SkillGap[];
}

const bandToLevel: Record<string, number> = {
  novice: 1,
  advanced_beginner: 2,
  competent: 3,
  proficient: 4,
  expert: 5,
};

export function RadarChart({ skills, gaps }: RadarChartProps) {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!svgRef.current || skills.length === 0) return;

    const width = 600;
    const height = 600;
    const margin = 80;
    const radius = Math.min(width, height) / 2 - margin;
    const levels = 5;

    // Clear previous content
    d3.select(svgRef.current).selectAll('*').remove();

    const svg = d3
      .select(svgRef.current)
      .attr('width', width)
      .attr('height', height)
      .attr('viewBox', [0, 0, width, height]);

    const g = svg
      .append('g')
      .attr('transform', `translate(${width / 2},${height / 2})`);

    // Create skill-to-target map from gaps
    const targetMap: Record<string, string> = {};
    gaps.forEach((gap) => {
      targetMap[gap.skill_name] = gap.required_band;
    });

    // Prepare data
    const data = skills.map((skill) => ({
      skill: skill.skill_name,
      current: bandToLevel[skill.assessed_band] || 1,
      target: bandToLevel[targetMap[skill.skill_name]] || bandToLevel[skill.assessed_band] || 3,
    }));

    const angleSlice = (Math.PI * 2) / data.length;

    // Draw concentric circles (web)
    const axisGrid = g.append('g').attr('class', 'axis-grid');

    for (let i = 0; i <= levels; i++) {
      const levelRadius = (radius / levels) * i;
      axisGrid
        .append('circle')
        .attr('cx', 0)
        .attr('cy', 0)
        .attr('r', levelRadius)
        .attr('fill', 'none')
        .attr('stroke', '#e5e7eb')
        .attr('stroke-width', i === 0 ? 0 : 1);

      if (i > 0) {
        axisGrid
          .append('text')
          .attr('x', 5)
          .attr('y', -levelRadius + 5)
          .attr('font-size', '10px')
          .attr('fill', '#9ca3af')
          .text(i.toString());
      }
    }

    // Draw axes
    const axis = g.append('g').attr('class', 'axes');

    data.forEach((d, i) => {
      const angle = angleSlice * i - Math.PI / 2;
      const lineX = Math.cos(angle) * radius;
      const lineY = Math.sin(angle) * radius;

      axis
        .append('line')
        .attr('x1', 0)
        .attr('y1', 0)
        .attr('x2', lineX)
        .attr('y2', lineY)
        .attr('stroke', '#d1d5db')
        .attr('stroke-width', 1);

      // Skill labels
      const labelRadius = radius + 20;
      const labelX = Math.cos(angle) * labelRadius;
      const labelY = Math.sin(angle) * labelRadius;

      axis
        .append('text')
        .attr('x', labelX)
        .attr('y', labelY)
        .attr('text-anchor', 'middle')
        .attr('dominant-baseline', 'middle')
        .attr('font-size', '12px')
        .attr('font-weight', '600')
        .attr('fill', '#374151')
        .text(d.skill);
    });

    // Helper to calculate polygon points
    const getPolygonPoints = (values: number[]) => {
      return values
        .map((value, i) => {
          const angle = angleSlice * i - Math.PI / 2;
          const r = (value / levels) * radius;
          const x = Math.cos(angle) * r;
          const y = Math.sin(angle) * r;
          return `${x},${y}`;
        })
        .join(' ');
    };

    // Draw target polygon (outline)
    const targetValues = data.map((d) => d.target);
    g.append('polygon')
      .attr('points', getPolygonPoints(targetValues))
      .attr('fill', 'none')
      .attr('stroke', '#f59e0b')
      .attr('stroke-width', 3)
      .attr('stroke-dasharray', '5,5')
      .attr('opacity', 0.8);

    // Draw current polygon (filled)
    const currentValues = data.map((d) => d.current);
    g.append('polygon')
      .attr('points', getPolygonPoints(currentValues))
      .attr('fill', '#8b5cf6')
      .attr('fill-opacity', 0.3)
      .attr('stroke', '#8b5cf6')
      .attr('stroke-width', 3)
      .attr('opacity', 0.9);

    // Draw current value dots
    currentValues.forEach((value, i) => {
      const angle = angleSlice * i - Math.PI / 2;
      const r = (value / levels) * radius;
      const x = Math.cos(angle) * r;
      const y = Math.sin(angle) * r;

      g.append('circle')
        .attr('cx', x)
        .attr('cy', y)
        .attr('r', 5)
        .attr('fill', '#8b5cf6')
        .attr('stroke', '#fff')
        .attr('stroke-width', 2);
    });

    // Legend
    const legend = svg.append('g').attr('transform', `translate(20, ${height - 40})`);

    legend
      .append('line')
      .attr('x1', 0)
      .attr('y1', 0)
      .attr('x2', 30)
      .attr('y2', 0)
      .attr('stroke', '#8b5cf6')
      .attr('stroke-width', 3);

    legend
      .append('text')
      .attr('x', 40)
      .attr('y', 5)
      .attr('font-size', '12px')
      .attr('fill', '#374151')
      .text('Current Level');

    legend
      .append('line')
      .attr('x1', 200)
      .attr('y1', 0)
      .attr('x2', 230)
      .attr('y2', 0)
      .attr('stroke', '#f59e0b')
      .attr('stroke-width', 3)
      .attr('stroke-dasharray', '5,5');

    legend
      .append('text')
      .attr('x', 240)
      .attr('y', 5)
      .attr('font-size', '12px')
      .attr('fill', '#374151')
      .text('Target Level');
  }, [skills, gaps]);

  return (
    <div className="w-full flex justify-center">
      <svg ref={svgRef} className="border rounded-lg shadow-sm bg-white" />
    </div>
  );
}
