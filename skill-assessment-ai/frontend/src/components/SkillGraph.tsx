import { useEffect, useRef } from 'react';
import * as d3 from 'd3';
import type { SkillAssessment } from '@/types';

interface SkillGraphProps {
  skills: SkillAssessment[];
}

interface Node extends d3.SimulationNodeDatum {
  id: string;
  skill: string;
  band: string;
  confidence: number;
}

interface Link extends d3.SimulationLinkDatum<Node> {
  source: string | Node;
  target: string | Node;
}

const bandToColor = {
  novice: '#9ca3af',
  advanced_beginner: '#3b82f6',
  competent: '#eab308',
  proficient: '#22c55e',
  expert: '#a855f7',
};

export function SkillGraph({ skills }: SkillGraphProps) {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!svgRef.current || skills.length === 0) return;

    const width = 800;
    const height = 600;

    // Clear previous content
    d3.select(svgRef.current).selectAll('*').remove();

    // Create nodes from skills
    const nodes: Node[] = skills.map((skill, i) => ({
      id: `skill-${i}`,
      skill: skill.skill_name,
      band: skill.assessed_band,
      confidence: skill.confidence,
      x: width / 2,
      y: height / 2,
    }));

    // Create links (connect adjacent skills)
    const links: Link[] = [];
    for (let i = 0; i < nodes.length - 1; i++) {
      links.push({
        source: nodes[i].id,
        target: nodes[i + 1].id,
      });
    }

    const svg = d3
      .select(svgRef.current)
      .attr('width', width)
      .attr('height', height)
      .attr('viewBox', [0, 0, width, height]);

    // Create gradient definitions
    const defs = svg.append('defs');
    const gradient = defs
      .append('linearGradient')
      .attr('id', 'link-gradient')
      .attr('gradientUnits', 'userSpaceOnUse');
    gradient.append('stop').attr('offset', '0%').attr('stop-color', '#a78bfa');
    gradient.append('stop').attr('offset', '100%').attr('stop-color', '#c084fc');

    // Create force simulation
    const simulation = d3
      .forceSimulation(nodes)
      .force(
        'link',
        d3
          .forceLink(links)
          .id((d: any) => d.id)
          .distance(150)
      )
      .force('charge', d3.forceManyBody().strength(-300))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collision', d3.forceCollide().radius(60));

    // Create links
    const link = svg
      .append('g')
      .selectAll('line')
      .data(links)
      .join('line')
      .attr('stroke', 'url(#link-gradient)')
      .attr('stroke-width', 2)
      .attr('opacity', 0.6);

    // Create nodes
    const node = svg
      .append('g')
      .selectAll('g')
      .data(nodes)
      .join('g')
      .call(
        d3
          .drag<SVGGElement, Node>()
          .on('start', dragstarted)
          .on('drag', dragged)
          .on('end', dragended) as any
      );

    // Add circles
    node
      .append('circle')
      .attr('r', (d) => 30 + d.confidence * 20)
      .attr('fill', (d) => bandToColor[d.band as keyof typeof bandToColor] || '#9ca3af')
      .attr('stroke', '#fff')
      .attr('stroke-width', 3)
      .attr('opacity', 0.9)
      .style('cursor', 'pointer')
      .on('mouseover', function () {
        const elem = d3.select(this);
        const nodeData = elem.datum() as Node;
        elem
          .transition()
          .duration(200)
          .attr('r', 35 + nodeData.confidence * 20)
          .attr('opacity', 1);
      })
      .on('mouseout', function () {
        const elem = d3.select(this);
        const nodeData = elem.datum() as Node;
        elem
          .transition()
          .duration(200)
          .attr('r', 30 + nodeData.confidence * 20)
          .attr('opacity', 0.9);
      });

    // Add skill names
    node
      .append('text')
      .text((d) => d.skill)
      .attr('text-anchor', 'middle')
      .attr('dy', -40)
      .attr('font-size', '12px')
      .attr('font-weight', 'bold')
      .attr('fill', '#1f2937')
      .style('pointer-events', 'none');

    // Add proficiency level
    node
      .append('text')
      .text((d) => d.band.toUpperCase())
      .attr('text-anchor', 'middle')
      .attr('dy', 4)
      .attr('font-size', '10px')
      .attr('font-weight', 'bold')
      .attr('fill', '#fff')
      .style('pointer-events', 'none');

    // Add confidence percentage
    node
      .append('text')
      .text((d) => `${Math.round(d.confidence * 100)}%`)
      .attr('text-anchor', 'middle')
      .attr('dy', 50)
      .attr('font-size', '11px')
      .attr('fill', '#6b7280')
      .style('pointer-events', 'none');

    // Update positions on simulation tick
    simulation.on('tick', () => {
      link
        .attr('x1', (d: any) => d.source.x)
        .attr('y1', (d: any) => d.source.y)
        .attr('x2', (d: any) => d.target.x)
        .attr('y2', (d: any) => d.target.y);

      node.attr('transform', (d) => `translate(${d.x},${d.y})`);
    });

    // Drag functions
    function dragstarted(event: any, d: Node) {
      if (!event.active) simulation.alphaTarget(0.3).restart();
      d.fx = d.x;
      d.fy = d.y;
    }

    function dragged(event: any, d: Node) {
      d.fx = event.x;
      d.fy = event.y;
    }

    function dragended(event: any, d: Node) {
      if (!event.active) simulation.alphaTarget(0);
      d.fx = null;
      d.fy = null;
    }

    return () => {
      simulation.stop();
    };
  }, [skills]);

  return (
    <div className="w-full flex justify-center">
      <svg ref={svgRef} className="border rounded-lg shadow-lg bg-gradient-to-br from-purple-50 to-pink-50" />
    </div>
  );
}
