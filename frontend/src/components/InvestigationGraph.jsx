import React, { useEffect, useMemo, useState } from 'react';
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
import { EyeOff, GitCommitHorizontal, Orbit } from 'lucide-react';
import {
  CONFIDENCE_META,
  INDICATOR_META,
  formatRelationshipLabel,
} from '../utils/indicatorConfig';

function IndicatorNode({ data, selected }) {
  const meta = INDICATOR_META[data.type] || INDICATOR_META.domain;
  const conf =
    CONFIDENCE_META[data.attribution_strength] || CONFIDENCE_META.High;
  const dimmed = data.dimmed;

  return (
    <div
      style={{
        backgroundColor: meta.nodeBg,
        borderColor: selected
          ? '#ffffff'
          : data.is_seed
          ? '#38bdf8'
          : meta.nodeBorder,
      }}
      className={`min-w-[185px] max-w-[230px] rounded-xl border-2 px-3 py-2.5 shadow-lg transition-all ${
        data.is_seed ? 'ring-2 ring-sky-400/50' : ''
      } ${data.is_contextual_only ? 'border-dashed' : ''} ${
        dimmed ? 'opacity-35' : 'opacity-100'
      }`}
    >
      <Handle
        type="target"
        position={data.layoutMode === 'hierarchy' ? Position.Left : Position.Top}
        className="!bg-slate-400 !w-2 !h-2 !border-none"
      />

      <div className="flex items-center justify-between gap-1.5 mb-1">
        <span
          className={`px-1.5 py-0.5 rounded text-[10px] font-semibold border ${meta.badgeClass}`}
        >
          {meta.shortLabel}
        </span>

        <div className="flex items-center gap-1.5">
          <span
            className="w-2 h-2 rounded-full"
            style={{ backgroundColor: conf.edgeColor }}
            title={`Attribution: ${data.attribution_strength}`}
          />
          {data.is_seed ? (
            <span className="text-[10px] font-semibold text-sky-300 uppercase tracking-wide">
              Seed
            </span>
          ) : data.is_contextual_only ? (
            <span className="text-[10px] text-amber-300">Context</span>
          ) : (
            <span className="text-[10px] text-slate-400">
              Hop {data.hop_distance}
            </span>
          )}
        </div>
      </div>

      <div className="text-xs font-mono font-semibold text-slate-100 truncate">
        {data.value}
      </div>

      <div className="text-[10px] text-slate-400 mt-1 flex items-center justify-between">
        <span>{meta.label}</span>
        <span>{data.attribution_strength}</span>
      </div>

      <Handle
        type="source"
        position={
          data.layoutMode === 'hierarchy' ? Position.Right : Position.Bottom
        }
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
  const centerX = 440;
  const centerY = 270;

  for (const [hop, items] of groups.entries()) {
    if (hop === 0) {
      items.forEach((n, idx) =>
        positions.set(n.id, { x: centerX + idx * 40, y: centerY })
      );
      continue;
    }

    const count = items.length;
    const radiusX = Math.max(240 * hop, count * 38);
    const radiusY = Math.max(180 * hop, count * 28);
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

function computeHierarchyLayout(graphNodes) {
  const groups = new Map();
  for (const node of graphNodes) {
    const hop = node.hop_distance ?? 0;
    if (!groups.has(hop)) groups.set(hop, []);
    groups.get(hop).push(node);
  }

  const positions = new Map();
  const xStep = 280;
  const yStep = 125;

  const sortedHops = Array.from(groups.keys()).sort((a, b) => a - b);
  for (const hop of sortedHops) {
    const items = groups.get(hop);
    const totalHeight = (items.length - 1) * yStep;
    const startY = 270 - totalHeight / 2;
    items.forEach((n, idx) => {
      positions.set(n.id, {
        x: 60 + hop * xStep,
        y: Math.round(startY + idx * yStep),
      });
    });
  }
  return positions;
}

export default function InvestigationGraph({
  graph,
  relationships = [],
  selectedNodeId = null,
  selectedEdgeId = null,
  onSelectNode,
  onSelectEdge,
  readOnly = false,
}) {
  const [layoutMode, setLayoutMode] = useState('radial');
  const [hideWeakContext, setHideWeakContext] = useState(false);
  const [highConfOnly, setHighConfOnly] = useState(false);

  const { initialNodes, initialEdges } = useMemo(() => {
    const rawNodes = graph?.nodes || [];
    const rawEdges = graph?.edges || [];
    const relMap = new Map(relationships.map((r) => [r.id, r]));

    const visibleEdges = rawEdges.filter((e) => {
      if (hideWeakContext && e.is_weak_context) return false;
      if (highConfOnly && e.confidence_level !== 'High') return false;
      return true;
    });

    const connectedToVisible = new Set();
    for (const e of visibleEdges) {
      connectedToVisible.add(e.source);
      connectedToVisible.add(e.target);
    }

    const visibleNodes = rawNodes.filter((n) => {
      if (n.is_seed) return true;
      if (hideWeakContext && n.is_contextual_only) return false;
      if (highConfOnly && !connectedToVisible.has(n.id)) return false;
      return true;
    });

    const positions =
      layoutMode === 'hierarchy'
        ? computeHierarchyLayout(visibleNodes)
        : computeRadialLayout(visibleNodes);

    const highlightedNeighbors = new Set();
    if (selectedNodeId) {
      highlightedNeighbors.add(selectedNodeId);
      for (const e of visibleEdges) {
        if (e.source === selectedNodeId) highlightedNeighbors.add(e.target);
        if (e.target === selectedNodeId) highlightedNeighbors.add(e.source);
      }
    }

    const flowNodes = visibleNodes.map((n) => ({
      id: n.id,
      type: 'indicator',
      position: positions.get(n.id) || { x: 0, y: 0 },
      selected: n.id === selectedNodeId,
      data: {
        ...n,
        layoutMode,
        dimmed:
          Boolean(selectedNodeId) && !highlightedNeighbors.has(n.id),
      },
    }));

    const flowEdges = visibleEdges.map((e) => {
      const conf = CONFIDENCE_META[e.confidence_level] || CONFIDENCE_META.Low;
      const fullRel = relMap.get(e.id);
      const isFocusEdge =
        (selectedNodeId &&
          (e.source === selectedNodeId || e.target === selectedNodeId)) ||
        e.id === selectedEdgeId;

      return {
        id: e.id,
        source: e.source,
        target: e.target,
        label: `${formatRelationshipLabel(e.relationship_type)} • ${
          e.confidence_level
        }`,
        animated: !e.is_weak_context && e.confidence_level === 'High',
        style: {
          stroke: isFocusEdge ? '#38bdf8' : conf.edgeColor,
          strokeWidth: isFocusEdge ? 3 : e.is_weak_context ? 1.5 : 2.2,
          strokeDasharray: e.is_weak_context ? '5,5' : undefined,
          opacity:
            selectedNodeId && !isFocusEdge
              ? 0.25
              : e.is_weak_context
              ? 0.75
              : 1,
        },
        labelStyle: {
          fill: isFocusEdge ? '#e0f2fe' : '#cbd5e1',
          fontSize: 10,
          fontWeight: isFocusEdge ? 600 : 500,
        },
        labelBgStyle: {
          fill: '#0f172a',
          fillOpacity: 0.9,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isFocusEdge ? '#38bdf8' : conf.edgeColor,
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
  }, [
    graph,
    relationships,
    layoutMode,
    hideWeakContext,
    highConfOnly,
    selectedNodeId,
    selectedEdgeId,
  ]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  useEffect(() => {
    setNodes(initialNodes);
    setEdges(initialEdges);
  }, [initialNodes, initialEdges, setNodes, setEdges]);

  return (
    <div className="space-y-2.5">
      {!readOnly && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-900/70 border border-slate-800 px-3.5 py-2 text-xs">
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400 mr-1">Layout:</span>
            <button
              type="button"
              onClick={() => setLayoutMode('radial')}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border transition-colors ${
                layoutMode === 'radial'
                  ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                  : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
              }`}
            >
              <Orbit className="w-3.5 h-3.5" />
              Radial Rings
            </button>
            <button
              type="button"
              onClick={() => setLayoutMode('hierarchy')}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border transition-colors ${
                layoutMode === 'hierarchy'
                  ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                  : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
              }`}
            >
              <GitCommitHorizontal className="w-3.5 h-3.5" />
              Hop Hierarchy
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="inline-flex items-center gap-1.5 text-slate-300 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={hideWeakContext}
                onChange={(e) => setHideWeakContext(e.target.checked)}
                className="rounded border-slate-700 bg-slate-950 text-sky-500"
              />
              <EyeOff className="w-3.5 h-3.5 text-slate-400" />
              Hide weak decoys
            </label>

            <label className="inline-flex items-center gap-1.5 text-slate-300 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={highConfOnly}
                onChange={(e) => setHighConfOnly(e.target.checked)}
                className="rounded border-slate-700 bg-slate-950 text-emerald-500"
              />
              High confidence only
            </label>
          </div>
        </div>
      )}

      <div className="h-[540px] w-full rounded-xl overflow-hidden border border-slate-800 bg-slate-950 relative">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeClick={(_, node) => onSelectNode?.(node.data)}
          onEdgeClick={(_, edge) => onSelectEdge?.(edge.data)}
          onPaneClick={() => {
            onSelectNode?.(null);
            onSelectEdge?.(null);
          }}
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
            High Confidence
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-4 h-0.5 bg-amber-400 inline-block" />
            Medium (Tooling)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-4 h-0.5 border-t border-dashed border-slate-400 inline-block" />
            Low / Very Low (No Pivot)
          </span>
        </div>
      </div>
    </div>
  );
}
