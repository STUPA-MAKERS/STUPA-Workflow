/**
 * Derived canvas view model of the flow editor.
 *
 * It computes all read-only geometry from the graph and from the drill-down and
 * selection state: nodes, edges, group boxes, proxies and bounds. The module stays pure
 * with respect to its inputs. Labels arrive through callbacks, so the i18n and catalog
 * lookups stay in the component.
 *
 * The places come from the automatic layout of the level (`layoutInput` in,
 * `deps.layout` back, see `flow-elk.ts`). Without a layout (no layouter, or it failed),
 * the boxes stand at the stored positions and the lines are plain curves. While a newer
 * input waits for its layout, a line without a route is left out, so no curve flashes up.
 *
 * The level is drawn in BPMN notation (spec 003173): a start event before the initial state, an
 * end event after each terminal state, and an exclusive gateway after each vote state. The
 * branches of a vote leave the gateway. These shapes are boxes of the layout like the states, and
 * the lines that join them to their state have negative indices (`bpmnLinks`), so no transition
 * index is taken.
 */
import { type Signal, computed } from '@angular/core';
import type { FlowGraph, FlowGroup, StateDef, TransitionDef } from '../admin.models';
import {
  DOT_GAP,
  DOT_PAD,
  EVENT_D,
  GATEWAY_D,
  GROUP_H,
  GROUP_W,
  MARGIN,
  NODE_H,
  NODE_W,
  PROXY_COL_GAP,
  PROXY_GAP,
  PROXY_H,
  PROXY_W,
  type EdgeEnds,
  type EndRef,
  type GroupBox,
  type GuardGroup,
  type Point,
  type ProxyBox,
  type Selection,
  type ViewRect,
} from './flow-editor.models';
import { DOT_FONT, type LayoutInput, type LevelLayout, NODE_FONT, textWidth } from './flow-elk';
import { outDots, sortedBranchDots } from './flow-guard.util';
import {
  breadcrumbPath,
  buildGroupById,
  buildParentGroupId,
  buildStateOwnerId,
  computeEdgeEnds,
  deepStateKeys,
} from './flow-level.util';
import type {
  TransitionDef as KitTransitionDef,
} from '@stupa-makers/ui-kit/views/flow-editor';
import { asKit } from '@core/kit/kit-names';

export interface CanvasNodeDot {
  readonly id: string;
  readonly branch: string | null;
  readonly guard: TransitionDef['guard'] | null;
  readonly cy: number;
  readonly label: string;
}

export interface CanvasNode {
  readonly key: string;
  readonly label: string;
  readonly kind: string;
  readonly color: string | null;
  readonly isInitial: boolean;
  /** A terminal state: the node carries the tag "Endzustand" under its label. */
  readonly isTerminal: boolean;
  /** A vote state that takes its team from the cost center: the node carries the
   *  tag "Team: aus Kostenstelle" under its label. */
  readonly teamFromBudget: boolean;
  readonly selected: boolean;
  readonly multi: boolean;
  /** Not related to the focused state or transition: drawn faint. */
  readonly dim: boolean;
  readonly x: number;
  readonly y: number;
  /** The width fits the label. */
  readonly w: number;
  readonly h: number;
  readonly dots: readonly CanvasNodeDot[];
}

/** A BPMN start or end event. */
export interface CanvasEvent {
  readonly id: string;
  readonly kind: 'start' | 'end';
  readonly x: number;
  readonly y: number;
  readonly size: number;
  readonly dim: boolean;
}

/** The exclusive gateway after a vote state, with the branch dots of the vote. */
export interface CanvasGateway {
  /** The key of the vote state. */
  readonly key: string;
  readonly x: number;
  readonly y: number;
  readonly size: number;
  readonly selected: boolean;
  readonly dim: boolean;
  readonly dots: readonly CanvasNodeDot[];
}

/** The frame of the open group: an expanded sub-process around the boxes of the level. */
export interface CanvasFrame {
  readonly name: string;
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
}

/** A line of the notation: from the start event, to an end event or to a gateway. */
export interface CanvasLink {
  readonly id: string;
  readonly d: string;
  readonly dim: boolean;
}

export interface CanvasEdge {
  readonly index: number;
  readonly d: string;
  /** Centre of the label. */
  readonly mx: number;
  readonly my: number;
  /** The label text; empty for a line without a label (a later member of a bundle). */
  readonly label: string;
  /** The line carries a label (a name or the bolt of an automatic transition). */
  readonly labeled: boolean;
  readonly automatic: boolean;
  /** The transition has a guard: the line starts with the conditional marker. */
  readonly conditional: boolean;
  readonly color: string | null;
  readonly selected: boolean;
  /** Not related to the focused state or transition: drawn faint. */
  readonly dim: boolean;
}

export interface FlowCanvasViewDeps {
  readonly graph: Signal<FlowGraph>;
  readonly currentGroupId: Signal<string | null>;
  readonly selection: Signal<Selection>;
  readonly multiSel: Signal<ReadonlySet<string>>;
  readonly multiSelGroups: Signal<ReadonlySet<string>>;
  /** The state under the pointer: it has the focus while no transition is selected. */
  readonly hover: Signal<string | null>;
  /**
   * The automatic layout of the level, once it answers. While a newer `layoutInput`
   * waits for its layout, the places of the last one stay and the lines are left out
   * (`routes` is empty): the transition indices of the old routes may be stale.
   */
  readonly layout: Signal<LevelLayout | null>;
  readonly stateLabel: (s: StateDef) => string;
  readonly guardDotLabel: (g: GuardGroup) => string;
}

/** One visible transition between two boxes of the level. */
interface LevelLink {
  readonly index: number;
  readonly t: TransitionDef;
  /** The box of the source state, for the focus. */
  readonly src: string;
  /** The box the line starts at: the source, or the gateway of a vote branch. */
  readonly from: string;
  readonly port: string;
  /** Start of the line relative to the source box. */
  readonly sx: number;
  readonly sy: number;
  readonly dst: string;
}

export interface FlowCanvasView {
  readonly positions: Signal<Record<string, Point>>;
  readonly groups: Signal<readonly FlowGroup[]>;
  readonly groupById: Signal<ReadonlyMap<string, FlowGroup>>;
  readonly parentGroupId: Signal<ReadonlyMap<string, string>>;
  readonly stateOwnerId: Signal<ReadonlyMap<string, string>>;
  readonly currentGroup: Signal<FlowGroup | undefined>;
  readonly breadcrumbs: Signal<readonly FlowGroup[]>;
  readonly visibleStates: Signal<readonly StateDef[]>;
  readonly childGroups: Signal<readonly FlowGroup[]>;
  readonly edgeEnds: Signal<readonly (EdgeEnds | null)[]>;
  readonly groupBoxes: Signal<readonly GroupBox[]>;
  readonly proxies: Signal<{
    readonly left: readonly ProxyBox[];
    readonly right: readonly ProxyBox[];
  }>;
  readonly nodes: Signal<readonly CanvasNode[]>;
  readonly events: Signal<readonly CanvasEvent[]>;
  readonly gateways: Signal<readonly CanvasGateway[]>;
  readonly frame: Signal<CanvasFrame | null>;
  readonly edges: Signal<readonly CanvasEdge[]>;
  readonly links: Signal<readonly CanvasLink[]>;
  /** What the automatic layout needs to place the level. */
  readonly layoutInput: Signal<LayoutInput>;
  readonly contentBounds: Signal<ViewRect>;
  readonly deepKeys: (groupId: string) => readonly string[];
}

/** Node height grows once the dots no longer fit the base height at fixed spacing. */
function nodeHeight(dotCount: number): number {
  return Math.max(NODE_H, 2 * DOT_PAD + Math.max(0, dotCount - 1) * DOT_GAP);
}

/** Box id of a state, a group box and a proxy in the layout. */
const stateBox = (key: string): string => `state:${key}`;
const groupBox = (id: string): string => `group:${id}`;
const proxyBox = (side: 'l' | 'r', pid: string): string => `proxy-${side}:${pid}`;
const gatewayBox = (key: string): string => `gateway:${key}`;
const endBox = (key: string): string => `end:${key}`;
const START_BOX = 'start';
/** The port of a vote state that leads to its gateway. */
const GATEWAY_PORT = 'gateway';

/** A line of the notation: from a box (and port) to a box, with a negative index. */
interface BpmnLink {
  readonly index: number;
  readonly src: string;
  readonly port: string;
  readonly dst: string;
  /** The state the line belongs to, for the focus. */
  readonly state: string;
}

/** A gateway is a square that holds its branch dots at the fixed spacing. */
function gatewaySize(n: number): number {
  return Math.max(GATEWAY_D, 2 * DOT_PAD + Math.max(0, n - 1) * DOT_GAP);
}

/** A node is as wide as its label needs, at least `NODE_W`. */
function nodeWidth(label: string): number {
  return Math.max(NODE_W, textWidth(label, NODE_FONT) + 40);
}

/** Y of a connector dot. The spacing is fixed and the column is centered vertically. */
function dotY(i: number, n: number, h: number): number {
  if (n <= 1) return h / 2;
  return h / 2 - ((n - 1) * DOT_GAP) / 2 + i * DOT_GAP;
}

/** Smooth (cubic Bézier) horizontal edge between two points. */
function edgePath(x1: number, y1: number, x2: number, y2: number): string {
  const dx = Math.max(Math.abs(x2 - x1) * 0.5, 30);
  return `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
}

/**
 * A state gets one dot per distinct guard and a default dot to draw a new edge without a guard.
 * The gateway of a vote state carries one labeled dot per branch (pass/fail). The lines of the
 * focus paint last, so they lie on top of the faint ones.
 */
export function createFlowCanvasView(deps: FlowCanvasViewDeps): FlowCanvasView {
  const positions = computed(() => deps.graph().layout?.positions ?? {});
  const groups = computed(() => deps.graph().layout?.groups ?? []);
  const groupById = computed(() => buildGroupById(groups()));
  const parentGroupId = computed(() => buildParentGroupId(groups()));
  const stateOwnerId = computed(() => buildStateOwnerId(groups()));

  const currentGroup = computed<FlowGroup | undefined>(() => {
    const id = deps.currentGroupId();
    return id ? groupById().get(id) : undefined;
  });

  const breadcrumbs = computed<readonly FlowGroup[]>(() =>
    breadcrumbPath(groupById(), parentGroupId(), deps.currentGroupId()),
  );

  const deepKeys = (groupId: string): readonly string[] => deepStateKeys(groupById(), groupId);

  const visibleStates = computed(() => {
    const ctx = deps.currentGroupId();
    const owner = stateOwnerId();
    return deps.graph().states.filter((s) => (owner.get(s.key) ?? null) === ctx);
  });

  const childGroups = computed(() => {
    const ctx = deps.currentGroupId();
    const parents = parentGroupId();
    return groups().filter((g) => (parents.get(g.id) ?? null) === ctx);
  });

  const edgeEnds = computed(() =>
    computeEdgeEnds(deps.graph(), deps.currentGroupId(), stateOwnerId(), parentGroupId()),
  );

  /** The size and the dots of each group box, before it has a place. */
  const groupShapes = computed(() => {
    const pos = positions();
    const ends = edgeEnds();
    return childGroups()
      .map((g) => {
        const dk = deepKeys(g.id);
        const pts = dk.map((k) => pos[k]).filter((p): p is Point => !!p);
        if (pts.length === 0) return null;
        const outCount = ends.filter((e) => e?.src.type === 'group' && e.src.id === g.id).length;
        const h = Math.max(GROUP_H, 2 * DOT_PAD + Math.max(0, outCount - 1) * DOT_GAP);
        const cx = (Math.min(...pts.map((p) => p.x)) + Math.max(...pts.map((p) => p.x)) + NODE_W) / 2;
        const cy = (Math.min(...pts.map((p) => p.y)) + Math.max(...pts.map((p) => p.y)) + NODE_H) / 2;
        return { g, dk, outCount, h, fx: cx - GROUP_W / 2, fy: cy - h / 2 };
      })
      .filter((b) => b !== null);
  });

  /** The label, the size and the dots of each visible state, before it has a place. */
  const nodeShapes = computed(() => {
    const pos = positions();
    const transitions = deps.graph().transitions ?? [];
    return visibleStates().map((s) => {
      const branches = sortedBranchDots(s.key, s.kind, asKit<readonly KitTransitionDef[]>(transitions), pos);
      const guardGroups = outDots(s.key, asKit<readonly KitTransitionDef[]>(transitions));
      const h = nodeHeight(guardGroups.length);
      const dots: CanvasNodeDot[] = guardGroups.map((gp, i) => ({
        id: gp.sig || 'out',
        branch: null,
        guard: gp.guard ?? null,
        cy: dotY(i, guardGroups.length, h),
        label: gp.sig ? deps.guardDotLabel(gp) : '',
      }));
      const size = gatewaySize(branches.length);
      const gateway = branches.length
        ? {
            size,
            dots: branches.map((b, i) => ({
              id: b,
              branch: b as string | null,
              guard: null as TransitionDef['guard'] | null,
              cy: dotY(i, branches.length, size),
              label: b,
            })),
          }
        : null;
      const label = deps.stateLabel(s);
      return { s, label, w: nodeWidth(label), h, dots, gateway };
    });
  });

  /** The outside ends while drilled in: sources (left column) and targets (right). */
  const proxyIds = computed(
    (): { readonly left: readonly string[]; readonly right: readonly string[] } => {
      if (deps.currentGroupId() === null) return { left: [], right: [] };
      const ends = edgeEnds().filter((e): e is EdgeEnds => !!e);
      const proxyPid = (end: EndRef): readonly string[] => (end.type === 'proxy' ? [end.pid] : []);
      return {
        left: [...new Set(ends.flatMap((e) => proxyPid(e.src)))],
        right: [...new Set(ends.flatMap((e) => proxyPid(e.dst)))],
      };
    },
  );

  /**
   * Every visible transition with its source box, its dot and its target box. A state
   * starts the line at its branch dot (pass/fail) or at the dot of its guard group; a
   * group box has one dot per outgoing line, in the order of the transitions.
   */
  const links = computed<readonly LevelLink[]>(() => {
    const transitions = deps.graph().transitions ?? [];
    const ends = edgeEnds();
    const shapes = new Map(nodeShapes().map((n) => [n.s.key, n]));
    const groupsBy = new Map(groupShapes().map((b) => [b.g.id, b]));
    /** The rank of a line among the earlier lines out of the same group box. */
    const groupOutRank = (index: number, id: string): number =>
      ends.slice(0, index).filter((e) => e?.src.type === 'group' && e.src.id === id).length;
    const source = (
      t: TransitionDef,
      end: EndRef,
      index: number,
    ): Pick<LevelLink, 'src' | 'from' | 'port' | 'sx' | 'sy'> | null => {
      switch (end.type) {
        case 'state': {
          const n = shapes.get(t.from);
          if (!n) return null;
          const branch = t.branch && n.gateway ? n.gateway.dots.find((d) => d.id === t.branch) : undefined;
          if (branch && n.gateway) {
            return { src: stateBox(t.from), from: gatewayBox(t.from), port: branch.id, sx: n.gateway.size, sy: branch.cy };
          }
          const id = (t.guard ? JSON.stringify(t.guard) : '') || 'out';
          const dot = n.dots.find((d) => d.id === id) ?? n.dots.find((d) => d.id === 'out') ?? n.dots[0];
          return { src: stateBox(t.from), from: stateBox(t.from), port: dot?.id ?? 'out', sx: n.w, sy: dot?.cy ?? n.h / 2 };
        }
        case 'group': {
          const b = groupsBy.get(end.id);
          if (!b) return null;
          const j = groupOutRank(index, end.id);
          return {
            src: groupBox(end.id),
            from: groupBox(end.id),
            port: `o${j}`,
            sx: GROUP_W,
            sy: dotY(j, b.outCount, b.h),
          };
        }
        case 'proxy':
          return { src: proxyBox('l', end.pid), from: proxyBox('l', end.pid), port: 'out', sx: PROXY_W, sy: PROXY_H / 2 };
      }
    };
    const target = (t: TransitionDef, end: EndRef): string | null => {
      switch (end.type) {
        case 'state':
          return shapes.has(t.to) ? stateBox(t.to) : null;
        case 'group':
          return groupsBy.has(end.id) ? groupBox(end.id) : null;
        case 'proxy':
          return proxyBox('r', end.pid);
      }
    };
    return transitions.flatMap((t, index): readonly LevelLink[] => {
      const e = ends[index];
      const from = e ? source(t, e.src, index) : null;
      const dst = e && from ? target(t, e.dst) : null;
      return from && dst !== null ? [{ index, t, ...from, dst }] : [];
    });
  });

  /**
   * The lines of the notation: the start event to the initial state, each terminal state to its
   * end event, and each vote state to its gateway.
   */
  const bpmnLinks = computed<readonly BpmnLink[]>(() => {
    const shapes = nodeShapes();
    const exit = (n: (typeof shapes)[number]): string => (n.dots.find((d) => d.id === 'out') ?? n.dots[0])?.id ?? 'out';
    const start = shapes
      .filter((n) => n.s.isInitial)
      .map((n) => ({ src: START_BOX, port: 'out', dst: stateBox(n.s.key), state: stateBox(n.s.key) }));
    const ends = shapes
      .filter((n) => n.s.isTerminal)
      .map((n) => ({ src: stateBox(n.s.key), port: exit(n), dst: endBox(n.s.key), state: stateBox(n.s.key) }));
    const gateways = shapes
      .filter((n) => n.gateway)
      .map((n) => ({ src: stateBox(n.s.key), port: GATEWAY_PORT, dst: gatewayBox(n.s.key), state: stateBox(n.s.key) }));
    return [...start, ...ends, ...gateways].map((l, i) => ({ ...l, index: -(i + 1) }));
  });

  const layoutInput = computed<LayoutInput>(() => {
    const { left, right } = proxyIds();
    return {
      boxes: [
        ...left.map((pid) => ({
          id: proxyBox('l', pid),
          w: PROXY_W,
          h: PROXY_H,
          ports: [{ id: 'out', y: PROXY_H / 2, label: '' }],
          layer: 'first' as const,
        })),
        ...(nodeShapes().some((n) => n.s.isInitial)
          ? [{ id: START_BOX, w: EVENT_D, h: EVENT_D, ports: [{ id: 'out', y: EVENT_D / 2, label: '' }], role: 'start' as const }]
          : []),
        ...nodeShapes().flatMap((n) => [
          {
            id: stateBox(n.s.key),
            w: n.w,
            h: n.h,
            ports: [
              ...n.dots.map((d) => ({ id: d.id, y: d.cy, label: d.label })),
              ...(n.gateway ? [{ id: GATEWAY_PORT, y: n.h / 2, label: '' }] : []),
            ],
            ...(n.s.isTerminal ? { role: 'end' as const } : {}),
          },
          ...(n.gateway
            ? [
                {
                  id: gatewayBox(n.s.key),
                  w: n.gateway.size,
                  h: n.gateway.size,
                  ports: n.gateway.dots.map((d) => ({ id: d.id, y: d.cy, label: d.label })),
                },
              ]
            : []),
          ...(n.s.isTerminal ? [{ id: endBox(n.s.key), w: EVENT_D, h: EVENT_D, ports: [], role: 'after' as const }] : []),
        ]),
        ...groupShapes().map((b) => ({
          id: groupBox(b.g.id),
          w: GROUP_W,
          h: b.h,
          ports: Array.from({ length: b.outCount }, (_, j) => ({
            id: `o${j}`,
            y: dotY(j, b.outCount, b.h),
            label: '',
          })),
        })),
        ...right.map((pid) => ({ id: proxyBox('r', pid), w: PROXY_W, h: PROXY_H, ports: [], layer: 'last' as const })),
      ],
      links: [
        ...links().map((l) => ({
          index: l.index,
          src: l.from,
          port: l.port,
          dst: l.dst,
          label: l.t.label?.['de'] ?? '',
          automatic: !!l.t.automatic,
        })),
        ...bpmnLinks().map((l) => ({ index: l.index, src: l.src, port: l.port, dst: l.dst, label: '', automatic: false, tight: true })),
      ],
    };
  });

  /**
   * The focus: the selected transition, else the state under the pointer, else the
   * selected state. Lines and boxes outside it are drawn faint.
   */
  const focus = computed<{
    readonly boxes: ReadonlySet<string>;
    readonly edge: number | null;
    readonly state: string | null;
  } | null>(() => {
    const sel = deps.selection();
    if (sel?.kind === 'transition') {
      const l = links().find((x) => x.index === sel.index);
      return l ? { boxes: new Set([l.src, l.dst]), edge: sel.index, state: null } : null;
    }
    const key = deps.hover() ?? (sel?.kind === 'state' ? sel.key : null);
    if (!key) return null;
    const box = stateBox(key);
    const linked = links().flatMap((l) => [
      ...(l.src === box ? [l.dst] : []),
      ...(l.dst === box ? [l.src] : []),
    ]);
    return { boxes: new Set([box, ...linked]), edge: null, state: box };
  });

  const placed = (id: string, fx: number, fy: number): Point => {
    const p = deps.layout()?.pos.get(id);
    return p ?? { x: fx, y: fy };
  };
  const placedAt = (id: string, fallback: Point): Point => placed(id, fallback.x, fallback.y);

  /** One box per sub-group. Without a layout it centres on its members. */
  const groupBoxes = computed<GroupBox[]>(() => {
    const multi = deps.multiSelGroups();
    return groupShapes().map((b) => {
      const p = placed(groupBox(b.g.id), b.fx, b.fy);
      return {
        id: b.g.id,
        name: b.g.name,
        color: b.g.color ?? null,
        multi: multi.has(b.g.id),
        x: p.x,
        y: p.y,
        w: GROUP_W,
        h: b.h,
        count: b.dk.length,
        deepKeys: b.dk,
        outCount: b.outCount,
        outDotYs: Array.from({ length: b.outCount }, (_, i) => dotY(i, b.outCount, b.h)),
      };
    });
  });

  const nodes = computed<CanvasNode[]>(() => {
    const pos = positions();
    const sel = deps.selection();
    const multi = deps.multiSel();
    const f = focus();
    return nodeShapes().map(({ s, label, w, h, dots }) => {
      const p = placed(stateBox(s.key), pos[s.key]?.x ?? 0, pos[s.key]?.y ?? 0);
      return {
        key: s.key,
        label,
        kind: s.kind ?? 'normal',
        color: s.color ?? null,
        isInitial: !!s.isInitial,
        isTerminal: !!s.isTerminal,
        teamFromBudget: s.kind === 'vote' && s.config?.teamSource === 'budget',
        selected: sel?.kind === 'state' && sel.key === s.key,
        multi: multi.has(s.key),
        dim: !!f && !f.boxes.has(stateBox(s.key)),
        x: p.x,
        y: p.y,
        w,
        h,
        dots,
      };
    });
  });

  /** The start event before the initial state and the end event after each terminal state. */
  const events = computed<CanvasEvent[]>(() => {
    const f = focus();
    const byKey = new Map(nodes().map((n) => [n.key, n]));
    const dimOf = (key: string): boolean => !!f && !f.boxes.has(stateBox(key));
    const beside = (key: string, side: 'before' | 'after'): Point => {
      const n = byKey.get(key);
      const x = !n ? 0 : side === 'before' ? n.x - EVENT_D - 48 : n.x + n.w + 48;
      return { x, y: (n?.y ?? 0) + ((n?.h ?? EVENT_D) - EVENT_D) / 2 };
    };
    const initial = nodeShapes().find((n) => n.s.isInitial);
    const start = initial
      ? [{ id: START_BOX, kind: 'start' as const, ...placedAt(START_BOX, beside(initial.s.key, 'before')), size: EVENT_D, dim: dimOf(initial.s.key) }]
      : [];
    const ends = nodeShapes()
      .filter((n) => n.s.isTerminal)
      .map((n) => ({
        id: endBox(n.s.key),
        kind: 'end' as const,
        ...placedAt(endBox(n.s.key), beside(n.s.key, 'after')),
        size: EVENT_D,
        dim: dimOf(n.s.key),
      }));
    return [...start, ...ends];
  });

  /** The gateway after each vote state, with the branch dots of the vote. */
  const gateways = computed<CanvasGateway[]>(() => {
    const byKey = new Map(nodes().map((n) => [n.key, n]));
    return nodeShapes().flatMap(({ s, gateway }) => {
      const n = byKey.get(s.key);
      if (!gateway || !n) return [];
      const fallback = { x: n.x + n.w + 48, y: n.y + (n.h - gateway.size) / 2 };
      return [{ key: s.key, ...placedAt(gatewayBox(s.key), fallback), size: gateway.size, selected: n.selected, dim: n.dim, dots: gateway.dots }];
    });
  });

  /** Proxy columns while drilled in. External sources go left, external targets right. */
  const proxies = computed<{ left: ProxyBox[]; right: ProxyBox[] }>(() => {
    const { left: leftIds, right: rightIds } = proxyIds();
    if (!leftIds.length && !rightIds.length) return { left: [], right: [] };
    const shapes = [...nodes(), ...groupBoxes()];
    const xs = shapes.flatMap((n) => [n.x, n.x + n.w]);
    const ys = shapes.map((n) => n.y);
    const minX = xs.length ? Math.min(...xs) : MARGIN;
    const maxX = xs.length ? Math.max(...xs) : MARGIN + NODE_W;
    const minY = ys.length ? Math.min(...ys) : MARGIN;
    const label = (pid: string): { label: string; isGroup: boolean } => {
      if (pid.startsWith('group:')) {
        const g = groupById().get(pid.slice('group:'.length));
        return { label: g?.name ?? pid, isGroup: true };
      }
      const key = pid.slice('state:'.length);
      const s = deps.graph().states.find((x) => x.key === key);
      return { label: s ? deps.stateLabel(s) : key, isGroup: false };
    };
    const make = (ids: readonly string[], side: 'l' | 'r', x: number): ProxyBox[] =>
      ids.map((pid, i) => ({ pid, ...label(pid), ...placed(proxyBox(side, pid), x, minY + i * PROXY_GAP) }));
    return {
      left: make(leftIds, 'l', minX - PROXY_COL_GAP),
      right: make(rightIds, 'r', maxX + PROXY_COL_GAP),
    };
  });

  const edges = computed<CanvasEdge[]>(() => {
    const sel = deps.selection();
    const layout = deps.layout();
    const routes = layout?.routes;
    const f = focus();
    const boxes = new Map<string, { readonly x: number; readonly y: number; readonly h: number }>([
      ...nodes().map((n) => [stateBox(n.key), n] as const),
      ...groupBoxes().map((b) => [groupBox(b.id), b] as const),
      ...proxies().left.map((p) => [proxyBox('l', p.pid), { ...p, h: PROXY_H }] as const),
      ...proxies().right.map((p) => [proxyBox('r', p.pid), { ...p, h: PROXY_H }] as const),
      ...gateways().map((g) => [gatewayBox(g.key), { ...g, h: g.size }] as const),
    ]);
    const laidOut = links().filter(({ index }) => !layout || routes!.has(index));
    const out = laidOut.map(({ index, t, src, from, sx, sy, dst }) => {
      const route = routes?.get(index);
      const bundle = route?.bundle ?? [index];
      const related = !f || (f.edge !== null ? bundle.includes(f.edge) : src === f.state || dst === f.state);
      const base = {
        index,
        automatic: !!t.automatic,
        conditional: !!t.guard && !t.branch,
        color: t.color ?? null,
        selected: sel?.kind === 'transition' && bundle.includes(sel.index),
        dim: !related,
      };
      if (route) {
        const text = route.label?.text ?? '';
        return {
          ...base,
          d: route.d,
          mx: route.label?.x ?? 0,
          my: route.label?.y ?? 0,
          label: text,
          labeled: !!route.label,
          automatic: bundle.length > 1 ? bundle.every((i) => !!deps.graph().transitions[i]?.automatic) : base.automatic,
          color: bundle.length > 1 ? null : base.color,
        };
      }
      const a = boxes.get(from);
      const b = boxes.get(dst);
      const x1 = (a?.x ?? 0) + sx;
      const y1 = (a?.y ?? 0) + sy;
      const x2 = b?.x ?? 0;
      const y2 = (b?.y ?? 0) + (b?.h ?? NODE_H) / 2;
      const label = t.label?.['de'] ?? '';
      return {
        ...base,
        d: edgePath(x1, y1, x2, y2),
        mx: (x1 + x2) / 2,
        my: (y1 + y2) / 2 - 10,
        label,
        labeled: !!label || base.automatic,
      };
    });
    return [...out.filter((e) => e.dim), ...out.filter((e) => !e.dim)];
  });

  /** The lines of the notation, from the routes of the layout or as plain curves. */
  const notationLinks = computed<CanvasLink[]>(() => {
    const layout = deps.layout();
    const routes = layout?.routes;
    const f = focus();
    const boxes = new Map<string, { readonly x: number; readonly y: number; readonly w: number; readonly h: number }>([
      ...nodes().map((n) => [stateBox(n.key), n] as const),
      ...events().map((e) => [e.id, { ...e, w: e.size, h: e.size }] as const),
      ...gateways().map((g) => [gatewayBox(g.key), { ...g, w: g.size, h: g.size }] as const),
    ]);
    return bpmnLinks()
      .filter(({ index }) => !layout || routes!.has(index))
      .map(({ index, src, dst, state }) => {
        const a = boxes.get(src);
        const b = boxes.get(dst);
        const d =
          routes?.get(index)?.d ??
          edgePath((a?.x ?? 0) + (a?.w ?? 0), (a?.y ?? 0) + (a?.h ?? 0) / 2, b?.x ?? 0, (b?.y ?? 0) + (b?.h ?? 0) / 2);
        return { id: `${src}>${dst}`, d, dim: !!f && !f.boxes.has(state) };
      });
  });

  /** The expanded sub-process around the boxes of the open group. */
  const frame = computed<CanvasFrame | null>(() => {
    const g = currentGroup();
    if (!g) return null;
    const rects = [
      ...nodes(),
      ...groupBoxes(),
      ...events().map((e) => ({ x: e.x, y: e.y, w: e.size, h: e.size })),
      ...gateways().map((e) => ({ x: e.x, y: e.y, w: e.size, h: e.size })),
    ];
    if (!rects.length) return null;
    const pad = 32;
    const x = Math.min(...rects.map((r) => r.x)) - pad;
    const y = Math.min(...rects.map((r) => r.y)) - pad - 16;
    return {
      name: g.name,
      x,
      y,
      w: Math.max(...rects.map((r) => r.x + r.w)) + pad - x,
      h: Math.max(...rects.map((r) => r.y + r.h)) + pad - y,
    };
  });

  /**
   * Content bbox of the current level: nodes with the labels of their dots, group
   * boxes and proxies.
   *
   * A proxy can sit left of x=0, so this returns the real bounds and not 0/0. The SVG
   * renders 1:1, that is, the viewBox equals the size. One user unit is one pixel.
   */
  const contentBounds = computed<ViewRect>(() => {
    const dotText = (n: CanvasNode): number =>
      Math.max(0, ...n.dots.map((d) => (d.label ? textWidth(d.label, DOT_FONT) + 14 : 0)));
    const { left, right } = proxies();
    const rects = [
      ...nodes().map((n) => ({ x: n.x, y: n.y, w: n.w + dotText(n), h: n.h })),
      ...groupBoxes(),
      ...[...left, ...right].map((p) => ({ x: p.x, y: p.y, w: PROXY_W, h: PROXY_H })),
      ...events().map((e) => ({ x: e.x, y: e.y, w: e.size, h: e.size })),
      ...gateways().map((g) => ({
        x: g.x,
        y: g.y,
        w: g.size + Math.max(0, ...g.dots.map((d) => textWidth(d.label, DOT_FONT) + 14)),
        h: g.size,
      })),
      ...(frame() ? [frame() as CanvasFrame] : []),
    ];
    const xs = rects.flatMap((b) => [b.x, b.x + b.w]);
    const ys = rects.flatMap((b) => [b.y, b.y + b.h]);
    if (!xs.length) return { x: 0, y: 0, w: 480, h: 320 };
    const minX = Math.min(...xs) - MARGIN;
    const minY = Math.min(...ys) - MARGIN;
    return {
      x: minX,
      y: minY,
      w: Math.max(Math.max(...xs) + MARGIN - minX, 480),
      h: Math.max(Math.max(...ys) + MARGIN - minY, 320),
    };
  });

  return {
    positions,
    groups,
    groupById,
    parentGroupId,
    stateOwnerId,
    currentGroup,
    breadcrumbs,
    visibleStates,
    childGroups,
    edgeEnds,
    groupBoxes,
    proxies,
    nodes,
    events,
    gateways,
    frame,
    edges,
    links: notationLinks,
    layoutInput,
    contentBounds,
    deepKeys,
  };
}
