import worldData from '@sample-data/world.json';
import relationshipsData from '@sample-data/relationships.json';
import {
  defaultConfidenceScore,
  normalizeConfidenceLevel,
  normalizeIndicatorType,
  normalizeSeedInput,
} from '../utils/indicatorConfig';

const WEAK_REL_TYPES = new Set([
  'hosted_on_ip',
  'uses_hosting_provider',
  'hosted_by_provider',
]);

const indicators = (worldData.indicators || []).map((ind) => ({
  ...ind,
  type: normalizeIndicatorType(ind.type || ind.category),
  label: ind.label || ind.value,
  first_seen: ind.first_seen ?? null,
  last_seen: ind.last_seen ?? null,
  metadata: ind.metadata || {},
}));

const byId = new Map(indicators.map((ind) => [ind.id, ind]));
const byValue = new Map(indicators.map((ind) => [ind.value.toLowerCase(), ind]));

const rawRelationships = (relationshipsData.relationships || []).map((rel) => {
  const sourceId = rel.source_id || rel.source;
  const targetId = rel.target_id || rel.target;
  const relType = rel.relationship_type || rel.type || 'related_to';
  const confLevel = normalizeConfidenceLevel(
    rel.confidence_level || rel.confidence || 'Low'
  );
  const confScore =
    typeof rel.confidence_score === 'number'
      ? rel.confidence_score
      : defaultConfidenceScore(confLevel);
  const isWeak =
    typeof rel.is_weak_context === 'boolean'
      ? rel.is_weak_context
      : WEAK_REL_TYPES.has(relType) || confLevel === 'Low' || confLevel === 'Very Low';

  return {
    ...rel,
    source_id: sourceId,
    target_id: targetId,
    source_value: rel.source_value || byId.get(sourceId)?.value || sourceId,
    target_value: rel.target_value || byId.get(targetId)?.value || targetId,
    relationship_type: relType,
    confidence_level: confLevel,
    confidence_score: confScore,
    is_weak_context: isWeak,
    evidence: rel.evidence || rel.explanation || 'Recorded in synthetic dataset.',
    observed_at: rel.observed_at ?? null,
  };
});

const CONFIDENCE_RANK = { High: 4, Medium: 3, Low: 2, 'Very Low': 1 };

function pickHigherConfidence(a, b) {
  return (CONFIDENCE_RANK[a] || 0) >= (CONFIDENCE_RANK[b] || 0) ? a : b;
}

export function getSampleHealth() {
  return {
    status: 'ok',
    dataset_loaded: indicators.length > 0,
    total_indicators: indicators.length,
    total_relationships: rawRelationships.length,
    supported_seed_types: ['domain', 'upi_id', 'phone'],
  };
}

export function getSampleWorldOverview() {
  const relCountByInd = new Map();
  const strongCountByInd = new Map();
  for (const rel of rawRelationships) {
    relCountByInd.set(rel.source_id, (relCountByInd.get(rel.source_id) || 0) + 1);
    relCountByInd.set(rel.target_id, (relCountByInd.get(rel.target_id) || 0) + 1);
    if (!rel.is_weak_context) {
      strongCountByInd.set(
        rel.source_id,
        (strongCountByInd.get(rel.source_id) || 0) + 1
      );
      strongCountByInd.set(
        rel.target_id,
        (strongCountByInd.get(rel.target_id) || 0) + 1
      );
    }
  }

  return {
    dataset_version: worldData.dataset_version || 'sample-v1',
    description:
      worldData.description ||
      'Synthetic cybercrime infrastructure dataset (strictly fictional indicators).',
    indicators: indicators.map((ind) => ({
      ...ind,
      relationship_count: relCountByInd.get(ind.id) || 0,
      strong_relationship_count: strongCountByInd.get(ind.id) || 0,
    })),
    relationships: rawRelationships,
  };
}

export function getSampleIndicatorDetails(idOrValue) {
  if (!idOrValue) return null;
  const indicator =
    byId.get(idOrValue) || byValue.get(String(idOrValue).toLowerCase());
  if (!indicator) return null;

  const connected = rawRelationships
    .filter((r) => r.source_id === indicator.id || r.target_id === indicator.id)
    .map((r) => {
      const isOutgoing = r.source_id === indicator.id;
      const peerId = isOutgoing ? r.target_id : r.source_id;
      const peer = byId.get(peerId) || {
        id: peerId,
        type: 'domain',
        value: isOutgoing ? r.target_value : r.source_value,
        label: isOutgoing ? r.target_value : r.source_value,
        first_seen: null,
        metadata: {},
      };
      return {
        relationship: r,
        direction: isOutgoing ? 'outgoing' : 'incoming',
        peer,
      };
    });

  return {
    indicator,
    connections: connected,
    strong_count: connected.filter((c) => !c.relationship.is_weak_context).length,
    weak_count: connected.filter((c) => c.relationship.is_weak_context).length,
  };
}

export function getSampleSuggestions(query = '', typeFilter = null) {
  const q = query.trim().toLowerCase();
  const allowed = new Set(['domain', 'upi_id', 'phone']);
  return indicators
    .filter((ind) => allowed.has(ind.type))
    .filter((ind) => !typeFilter || ind.type === typeFilter)
    .filter(
      (ind) =>
        !q ||
        ind.value.toLowerCase().includes(q) ||
        (ind.label || '').toLowerCase().includes(q)
    )
    .map((ind) => ({
      id: ind.id,
      type: ind.type,
      value: ind.value,
      label: ind.label || ind.value,
      first_seen: ind.first_seen || null,
    }));
}

export function runSampleInvestigation({
  indicator,
  indicator_type = null,
  max_depth = 4,
  include_weak_context = true,
}) {
  const started = performance.now();
  const cleaned = normalizeSeedInput(indicator);
  const seed = byValue.get(cleaned.toLowerCase());

  if (!seed) {
    const err = new Error(
      `Indicator "${cleaned}" was not found in the loaded synthetic dataset.`
    );
    err.status = 404;
    throw err;
  }

  if (indicator_type && seed.type !== indicator_type) {
    const err = new Error(
      `Indicator "${seed.value}" is registered as ${seed.type}, not ${indicator_type}.`
    );
    err.status = 400;
    throw err;
  }

  if (!['domain', 'upi_id', 'phone'].includes(seed.type)) {
    const err = new Error(
      `Unsupported seed type "${seed.type}". Supported inputs: domain, upi_id, phone.`
    );
    err.status = 400;
    throw err;
  }

  // Build adjacency list
  const adjacency = new Map();
  for (const rel of rawRelationships) {
    if (!adjacency.has(rel.source_id)) adjacency.set(rel.source_id, []);
    if (!adjacency.has(rel.target_id)) adjacency.set(rel.target_id, []);
    adjacency.get(rel.source_id).push({ rel, neighborId: rel.target_id });
    adjacency.get(rel.target_id).push({ rel, neighborId: rel.source_id });
  }

  // Confidence-gated BFS: pivot across strong links, attach weak context without expanding past it.
  const discoveredMap = new Map();
  discoveredMap.set(seed.id, {
    ...seed,
    hop_distance: 0,
    attribution_strength: 'High',
    is_contextual_only: false,
  });

  const includedRelIds = new Set();
  const queue = [{ id: seed.id, depth: 0 }];

  while (queue.length > 0) {
    const { id, depth } = queue.shift();
    if (depth >= max_depth) continue;

    const neighbors = adjacency.get(id) || [];
    for (const { rel, neighborId } of neighbors) {
      const neighbor = byId.get(neighborId);
      if (!neighbor) continue;

      if (rel.is_weak_context) {
        if (include_weak_context) {
          includedRelIds.add(rel.id);
          if (!discoveredMap.has(neighborId)) {
            discoveredMap.set(neighborId, {
              ...neighbor,
              hop_distance: depth + 1,
              attribution_strength: rel.confidence_level,
              is_contextual_only: true,
            });
          }
        }
        // Never enqueue weak-context neighbors for further pivoting.
        continue;
      }

      includedRelIds.add(rel.id);
      const existing = discoveredMap.get(neighborId);
      if (!existing) {
        discoveredMap.set(neighborId, {
          ...neighbor,
          hop_distance: depth + 1,
          attribution_strength: rel.confidence_level,
          is_contextual_only: false,
        });
        queue.push({ id: neighborId, depth: depth + 1 });
      } else {
        existing.attribution_strength = pickHigherConfidence(
          existing.attribution_strength,
          rel.confidence_level
        );
        if (existing.is_contextual_only) {
          existing.is_contextual_only = false;
          queue.push({ id: neighborId, depth: depth + 1 });
        }
      }
    }
  }

  // Also include contextual edges pointing INTO discovered weak nodes (e.g. decoy site on shared IP)
  // only when include_weak_context is true, without expanding beyond them.
  if (include_weak_context) {
    for (const [nodeId, nodeMeta] of [...discoveredMap.entries()]) {
      if (!nodeMeta.is_contextual_only) continue;
      for (const { rel, neighborId } of adjacency.get(nodeId) || []) {
        if (rel.is_weak_context && !discoveredMap.has(neighborId)) {
          const neighbor = byId.get(neighborId);
          if (!neighbor) continue;
          includedRelIds.add(rel.id);
          discoveredMap.set(neighborId, {
            ...neighbor,
            hop_distance: nodeMeta.hop_distance + 1,
            attribution_strength: rel.confidence_level,
            is_contextual_only: true,
          });
        }
      }
    }
  }

  const discoveredIndicators = Array.from(discoveredMap.values()).sort(
    (a, b) => a.hop_distance - b.hop_distance || a.id.localeCompare(b.id)
  );

  const relationships = rawRelationships
    .filter((rel) => includedRelIds.has(rel.id))
    .map((rel) => ({
      ...rel,
      source_value: byId.get(rel.source_id)?.value || rel.source_id,
      target_value: byId.get(rel.target_id)?.value || rel.target_id,
    }));

  const categoryCounts = {};
  for (const ind of discoveredIndicators) {
    categoryCounts[ind.type] = (categoryCounts[ind.type] || 0) + 1;
  }

  const strongCount = relationships.filter((r) => !r.is_weak_context).length;
  const weakCount = relationships.filter((r) => r.is_weak_context).length;

  const nodes = discoveredIndicators.map((ind) => ({
    id: ind.id,
    type: ind.type,
    value: ind.value,
    label: ind.label,
    is_seed: ind.id === seed.id,
    hop_distance: ind.hop_distance,
    attribution_strength: ind.attribution_strength,
    is_contextual_only: ind.is_contextual_only,
    first_seen: ind.first_seen || null,
    metadata: ind.metadata || {},
  }));

  const edges = relationships.map((rel) => ({
    id: rel.id,
    source: rel.source_id,
    target: rel.target_id,
    relationship_type: rel.relationship_type,
    confidence_score: rel.confidence_score,
    confidence_level: rel.confidence_level,
    is_weak_context: rel.is_weak_context,
    evidence: rel.evidence,
    observed_at: rel.observed_at || null,
  }));

  // Build explainable connection chains for non-seed domains and payment/contact nodes
  const connectionChains = relationships
    .filter((r) => !r.is_weak_context)
    .slice(0, 6)
    .map((r, index) => ({
      chain_id: `CHAIN-${String(index + 1).padStart(2, '0')}`,
      summary: `${r.source_value} ↔ ${r.target_value} (${r.relationship_type.replace(/_/g, ' ')})`,
      confidence_level: r.confidence_level,
      steps: [r.evidence],
    }));

  const elapsedMs = Math.max(1.2, Number((performance.now() - started).toFixed(2)));

  return {
    investigation_id: `INV-SAMPLE-${seed.id}`,
    investigated_at: new Date().toISOString(),
    elapsed_ms: elapsedMs,
    seed_indicator: seed,
    summary_stats: {
      total_indicators: discoveredIndicators.length,
      total_relationships: relationships.length,
      strong_connections: strongCount,
      weak_connections: weakCount,
      category_counts: categoryCounts,
    },
    discovered_indicators: discoveredIndicators,
    relationships,
    graph: { nodes, edges },
    connection_chains: connectionChains,
  };
}

export function generateSampleCaseFile(investigationResult) {
  const {
    investigation_id,
    seed_indicator,
    summary_stats,
    discovered_indicators,
    relationships,
    graph,
  } = investigationResult;

  const nonSeedDomains = discovered_indicators.filter(
    (d) => d.type === 'domain' && d.id !== seed_indicator.id && !d.is_contextual_only
  );
  const upis = discovered_indicators.filter((d) => d.type === 'upi_id');
  const phones = discovered_indicators.filter((d) => d.type === 'phone');
  const strongTechnical = discovered_indicators.filter((d) =>
    ['ssl_cert', 'phishing_kit', 'tracking_id'].includes(d.type) && !d.is_contextual_only
  );
  const weakLinks = relationships.filter((r) => r.is_weak_context);

  const executiveSummary = [
    `Investigation of suspicious ${seed_indicator.type.replace('_', ' ')} "${seed_indicator.value}" identified ${summary_stats.total_indicators} connected indicators across ${summary_stats.total_relationships} documented relationships.`,
    nonSeedDomains.length > 0
      ? `Strong technical fingerprints (${strongTechnical.map((t) => t.value).join(', ') || 'shared identifiers'}) link it to ${nonSeedDomains.length} additional suspicious domain(s): ${nonSeedDomains.map((d) => d.value).join(', ')}.`
      : 'No additional strongly linked domains were discovered beyond the immediate technical indicators.',
    weakLinks.length > 0
      ? `${weakLinks.length} weak hosting or provider relationship(s) were recorded strictly as context and excluded from campaign attribution.`
      : 'All recorded connections are backed by high-confidence technical matches.',
  ].join(' ');

  const evidenceTable = relationships.map((rel) => {
    const otherNode =
      rel.source_id === seed_indicator.id
        ? discovered_indicators.find((d) => d.id === rel.target_id)
        : discovered_indicators.find((d) => d.id === rel.source_id);
    const targetInd = otherNode || discovered_indicators[0];

    return {
      indicator_id: targetInd.id,
      indicator_value: `${rel.source_value} → ${rel.target_value}`,
      indicator_type: targetInd.type,
      relationship_summary: rel.relationship_type.replace(/_/g, ' '),
      supporting_evidence: rel.evidence,
      confidence_level: rel.confidence_level,
      is_weak_context: rel.is_weak_context,
    };
  });

  const relationshipAnalysis = relationships.map(
    (rel) => `[${rel.confidence_level}] ${rel.evidence}`
  );

  // Timeline strictly from dataset dates
  const timelineEvents = [];
  for (const ind of discovered_indicators) {
    if (ind.first_seen) {
      timelineEvents.push({
        date: ind.first_seen,
        indicator_id: ind.id,
        indicator_value: ind.value,
        event_description: `${ind.type.replace('_', ' ').toUpperCase()} "${ind.value}" first observed in synthetic dataset.`,
        source_record_id: ind.id,
      });
    }
  }
  timelineEvents.sort((a, b) => a.date.localeCompare(b.date));

  const recommendedActions = [];
  if (upis.length > 0) {
    recommendedActions.push({
      action_id: 'ACT-01',
      title: 'Refer suspicious UPI identifiers for payment review',
      recipient: 'Relevant Bank / Payment Investigation Team',
      rationale: `Investigation identified ${upis.length} synthetic payment handle(s) referenced by suspicious portals.`,
      supporting_indicators: upis.map((u) => u.value),
      priority: 'High',
    });
  }
  if (nonSeedDomains.length > 0 || seed_indicator.type === 'domain') {
    const domainList = [
      ...(seed_indicator.type === 'domain' ? [seed_indicator.value] : []),
      ...nonSeedDomains.map((d) => d.value),
    ];
    recommendedActions.push({
      action_id: `ACT-0${recommendedActions.length + 1}`,
      title: 'Submit connected domains for takedown assessment',
      recipient: 'Cybercrime Portal / Domain Abuse Authority',
      rationale: 'Connected domains share high-confidence technical fingerprints or payment handles.',
      supporting_indicators: domainList,
      priority: 'High',
    });
  }
  if (strongTechnical.length > 0) {
    recommendedActions.push({
      action_id: `ACT-0${recommendedActions.length + 1}`,
      title: 'Preserve technical fingerprints for forensic correlation',
      recipient: 'Digital Forensics / Threat Intel Unit',
      rationale: 'Shared certificates, phishing kits, and tracking IDs enable cross-case matching.',
      supporting_indicators: strongTechnical.map((t) => t.value),
      priority: 'Medium',
    });
  }
  if (phones.length > 0) {
    recommendedActions.push({
      action_id: `ACT-0${recommendedActions.length + 1}`,
      title: 'Include contact numbers as associated indicators',
      recipient: 'Telecom Fraud Verification Desk',
      rationale: 'Fictional helpline numbers were referenced across suspicious portals for further verification.',
      supporting_indicators: phones.map((p) => p.value),
      priority: 'Medium',
    });
  }

  return {
    overview: {
      case_id: `CASE-${investigation_id.replace('INV-', '')}`,
      investigation_id,
      seed_indicator: seed_indicator.value,
      seed_category: seed_indicator.type,
      generated_at: new Date().toISOString(),
      total_discovered_indicators: summary_stats.total_indicators,
      total_discovered_relationships: summary_stats.total_relationships,
      infrastructure_categories: Object.keys(summary_stats.category_counts),
    },
    executive_summary: executiveSummary,
    evidence_table: evidenceTable,
    relationship_analysis: relationshipAnalysis,
    graph_snapshot: graph,
    timeline: timelineEvents,
    recommended_actions: recommendedActions,
    limitations_and_confidence: {
      strong_evidence_summary: relationships
        .filter((r) => !r.is_weak_context)
        .map((r) => `${r.source_value} ↔ ${r.target_value} (${r.confidence_level})`),
      weak_evidence_summary: weakLinks.map(
        (r) => `${r.source_value} ↔ ${r.target_value}: ${r.evidence}`
      ),
      unverified_items: [
        'Underlying operator identities cannot be verified from synthetic infrastructure records.',
        'Shared hosting IP or commercial provider overlaps do not confirm common ownership.',
      ],
      cannot_conclude: [
        'This platform maps technical infrastructure only and never attributes activity to named individuals.',
        'Shared publicly leaked phishing kits indicate common tooling rather than definitive single-group control.',
      ],
    },
  };
}
