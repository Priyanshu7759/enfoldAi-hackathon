import React, { useEffect, useMemo } from 'react';
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  useEdgesState,
  useNodesState,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  CONFIDENCE_META,
  INDICATOR_META,
  formatRelationshipLabel,
} from '../utils/indicatorConfig';

function IndicatorNode({ data, selected }) {
  const meta = INDICATOR_META[data.type] || INDICATOR_META.domain;
  return (
    <div
      style={{
        backgroundColor: meta.nodeBg,
        borderColor: selected ? '#ffffff' : data.is_seed ? '#38bdf8' : meta.nodeBorder,
      }}
      className={`min-w-[175px] max-w-[220px] rounded-xl border-2 px-3 py-2.5 shadow-lg transition-all ${
        data.is_seed ? 'ring-2 ring-sky-400/50' : ''
      } ${data.is_contextual_only ? 'opacity-85 border-dashed' : ''}`}
    >
      <Handle
        type="target"
        position={Position.Top}
        className="!bg-slate-400 !w-2 !h-2 !border-none"
      />

      <div className="flex items-center justify-between gap-1.5 mb-1">
        <span
          className={`px-1.5 py-0.5 rounded text-[10px] font-semibold border ${meta.badgeClass}`}
        >
          {meta.shortLabel}
        </span>
        {data.is_seed ? (
          <span className="text-[10px] font-semibold text-sky-300 uppercase tracking-wide">
            Seed
          </span>
        ) : data.is_contextual_only ? (
          <span className="text-[10px] text-slate-400">Context</span>
        ) : (
          <span className="text-[10px] text-slate-400">
            Hop {data.hop_distance}
          </span>
        )}
      </div>

      <div className="text-xs font-mono font-semibold text-slate-100 truncate">
        {data.value}
      </div>

      <Handle
        type="source"
        position={Position.Bottom}
        className="!bg-slate-400 !w-2 !h-2 !border-none"
      />
    </div>
  );
}

const nodeTypes = { indicator: IndicatorNode };

function computeRadialLayout(graphNodes) {
  const groups = new Map();
  for (const node of graphNodes) {
    const hop = node.hop_distance ?? 0;
    if (!groups.has(hop)) groups.set(hop, []);
    groups.get(hop).push(node);
  }

  const positions = new Map();
  const centerX = 420;
  const centerY = 260;

  for (const [hop, items] of groups.entries()) {
    if (hop === 0) {
      items.forEach((n, idx) =>
        positions.set(n.id, { x: centerX + idx * 40, y: centerY })
      );
      continue;
    }

    const radiusX = 210 * hop;
    const radiusY = 155 * hop;
    const count = items.length;
    items.forEach((n, idx) => {
      const angle = (2 * Math.PI * idx) / count - Math.PI / 2;
      positions.set(n.id, {
        x: Math.round(centerX + radiusX * Math.cos(angle)),
        y: Math.round(centerY + radiusY * Math.sin(angle)),
      });
    });
  }

  return positions;
}

export default function InvestigationGraph({
  graph,
  relationships = [],
  onSelectNode,
  onSelectEdge,
}) {
  const { initialNodes, initialEdges } = useMemo(() => {
    const rawNodes = graph?.nodes || [];
    const rawEdges = graph?.edges || [];
    const positions = computeRadialLayout(rawNodes);
    const relMap = new Map(relationships.map((r) => [r.id, r]));

    const flowNodes = rawNodes.map((n) => ({
      id: n.id,
      type: 'indicator',
      position: positions.get(n.id) || { x: 0, y: 0 },
      data: n,
    }));

    const flowEdges = rawEdges.map((e) => {
      const conf = CONFIDENCE_META[e.confidence_level] || CONFIDENCE_META.Low;
      const fullRel = relMap.get(e.id);
      return {
        id: e.id,
        source: e.source,
        target: e.target,
        label: formatRelationshipLabel(e.relationship_type),
        animated: !e.is_weak_context && e.confidence_level === 'High',
        style: {
          stroke: conf.edgeColor,
          strokeWidth: e.is_weak_context ? 1.5 : 2.2,
          strokeDasharray: e.is_weak_context ? '5,5' : undefined,
        },
        labelStyle: {
          fill: '#cbd5e1',
          fontSize: 10,
          fontWeight: 500,
        },
        labelBgStyle: {
          fill: '#0f172a',
          fillOpacity: 0.85,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: conf.edgeColor,
          width: 14,
          height: 14,
        },
        data: {
          ...e,
          source_value: fullRel?.source_value || e.source,
          target_value: fullRel?.target_value || e.target,
        },
      };
    });

    return { initialNodes: flowNodes, initialEdges: flowEdges };
  }, [graph, relationships]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  useEffect(() => {
    setNodes(initialNodes);
    setEdges(initialEdges);
  }, [initialNodes, initialEdges, setNodes, setEdges]);

  return (
    <div className="h-[520px] w-full rounded-xl overflow-hidden border border-slate-800 bg-slate-950 relative">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeClick={(_, node) => onSelectNode?.(node.data)}
        onEdgeClick={(_, edge) => onSelectEdge?.(edge.data)}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        proOptions={{ hideAttribution: true }}
      >
        <Background color="#1e293b" gap={20} size={1} />
        <Controls className="!bg-slate-900 !border-slate-700 !text-slate-200" />
        <MiniMap
          nodeColor={(node) =>
            (INDICATOR_META[node.data?.type] || INDICATOR_META.domain).accent
          }
          maskColor="rgba(2, 6, 23, 0.75)"
          className="!bg-slate-900 !border !border-slate-800"
        />
      </ReactFlow>

      {/* Graph Legend */}
      <div className="absolute bottom-3 left-3 z-10 rounded-lg bg-slate-900/90 border border-slate-800 px-3 py-2 text-[11px] text-slate-300 flex flex-wrap items-center gap-3 pointer-events-none">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-4 h-0.5 bg-emerald-400 inline-block" />
          Strong Match
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-4 h-0.5 bg-amber-400 inline-block" />
          Medium (Tooling)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-4 h-0.5 border-t border-dashed border-slate-400 inline-block" />
          Weak Context (No Pivot)
        </span>
      </div>
    </div>
  );
}
