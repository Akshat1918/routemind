export default function NodeCodeBadge({ code, nodesByCode = {}, highlight = false, highlightColor = 'var(--rm-rose)' }) {
  const node = nodesByCode[code];
  const fullName = node ? node.name : code;
  const meta = node ? `${node.node_type.replace('_', ' ')} · ${node.country}` : 'Supply hub';

  return (
    <span className="group relative inline-flex">
      <span
        className="cursor-help rounded px-1.5 py-0.5 font-mono text-xs font-semibold transition"
        style={
          highlight
            ? { backgroundColor: highlightColor, color: '#ffffff' }
            : { backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }
        }
      >
        {code}
      </span>
      <span
        role="tooltip"
        className="rm-card pointer-events-none invisible absolute bottom-full left-1/2 z-30 mb-1.5 w-max max-w-[240px] -translate-x-1/2 rounded-lg px-2.5 py-1.5 text-left font-sans opacity-0 shadow-lg transition-all duration-150 group-hover:visible group-hover:opacity-100"
      >
        <span className="block text-[11px] font-bold leading-snug" style={{ color: 'var(--rm-text)' }}>
          {fullName}
        </span>
        <span className="block text-[10px] capitalize" style={{ color: 'var(--rm-text-muted)' }}>
          {code} · {meta}
        </span>
      </span>
    </span>
  );
}
