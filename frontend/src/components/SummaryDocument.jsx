import React, { useMemo } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';

// Renders an AI summary string as study notes. Everything is produced as React
// elements; the only HTML ever injected is KaTeX's own escaped output.
const KNOWN_SECTION_TITLES = new Set([
  'overview',
  'summary',
  'key concepts',
  'key concepts and definitions',
  'key facts',
  'important definitions',
  'definitions',
  'examples',
  'examples from the document',
  'formulas',
  'formulas or processes',
  'formula',
  'revision checklist',
  'key points',
  'main topics',
  'exam tips',
  'common mistakes',
  'worked examples',
  'timeline',
  'steps',
  'process',
]);

const CALLOUT_LABELS = [
  'definition',
  'definitions',
  'example',
  'examples',
  'key idea',
  'key point',
  'note',
  'remember',
  'exam tip',
  'formula',
  'common mistake',
  'tip',
];

const stripInlineMarkers = (value) => value.replace(/[*_`#]/g, '').trim();

const normalizeTitle = (value) =>
  stripInlineMarkers(value)
    .replace(/^\s*\d{1,2}[.)]\s*/, '')
    .replace(/[.:;!?]+\s*$/, '')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase();

const looksLikeSectionTitle = (value) => {
  const clean = stripInlineMarkers(value);
  if (!clean || clean.length > 80 || /[.!?]$/.test(clean)) {
    return false;
  }
  if (KNOWN_SECTION_TITLES.has(normalizeTitle(clean))) {
    return true;
  }
  const words = clean.split(/\s+/);
  return (
    words.length <= 5 &&
    words.every((word) => /^[A-Z0-9][\w'’()/&-]*$/.test(word) || ['and', 'or', 'of', 'from'].includes(word))
  );
};

const matchCallout = (text) => {
  const compact = text.trim().replace(/\s+/g, ' ');
  const match = compact.match(/^\**\s*([A-Za-z][A-Za-z\s]{2,24}?)\s*\**\s*[:\u2013-]\s*(.+)$/);
  if (!match) {
    return null;
  }
  const label = match[1].replace(/\*/g, '').trim();
  if (!CALLOUT_LABELS.includes(label.toLowerCase())) {
    return null;
  }
  // "**Definition:** text" leaves a cosmetic "**" on the body, while
  // "Definition: **term** is" needs its pair kept so renderInline can bold it.
  let body = match[2].trim();
  if (body.startsWith('**') && !body.slice(2).includes('**')) {
    body = body.slice(2).trim();
  }
  return { label, text: body };
};

const isTableSeparator = (line) =>
  /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(line);

const splitTableRow = (line) => {
  let row = line.trim();
  if (row.startsWith('|')) row = row.slice(1);
  if (row.endsWith('|')) row = row.slice(0, -1);
  return row.split('|').map((cell) => cell.trim());
};

const parseBlocks = (raw) => {
  const lines = String(raw || '')
    .replace(/\r\n?/g, '\n')
    .split('\n');
  const blocks = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];
    if (!line.trim()) {
      index += 1;
      continue;
    }

    // Fenced code block
    if (/^\s*```/.test(line)) {
      const code = [];
      index += 1;
      while (index < lines.length && !/^\s*```/.test(lines[index])) {
        code.push(lines[index]);
        index += 1;
      }
      index += 1;
      blocks.push({ type: 'code', text: code.join('\n') });
      continue;
    }

    // Display math: $$ ... $$ or \[ ... \]
    const singleLineMath = line.trim().match(/^\$\$(.+)\$\$$/) || line.trim().match(/^\\\[(.+)\\\]$/);
    if (singleLineMath) {
      blocks.push({ type: 'math', tex: singleLineMath[1].trim() });
      index += 1;
      continue;
    }
    if (/^\s*\$\$\s*$/.test(line) || /^\s*\\\[\s*$/.test(line)) {
      const closing = /^\s*\$\$\s*$/.test(line) ? /^\s*\$\$\s*$/ : /^\s*\\\]\s*$/;
      const tex = [];
      index += 1;
      while (index < lines.length && !closing.test(lines[index])) {
        tex.push(lines[index]);
        index += 1;
      }
      index += 1;
      if (tex.join(' ').trim()) {
        blocks.push({ type: 'math', tex: tex.join('\n').trim() });
      }
      continue;
    }

    if (/^\s*([-*_])\s*\1\s*\1[\s\-*_]*$/.test(line)) {
      blocks.push({ type: 'rule' });
      index += 1;
      continue;
    }

    // Pipe table
    if (line.includes('|') && lines[index + 1] && isTableSeparator(lines[index + 1])) {
      const header = splitTableRow(line);
      const rows = [];
      index += 2;
      while (index < lines.length && lines[index].includes('|') && lines[index].trim()) {
        rows.push(splitTableRow(lines[index]));
        index += 1;
      }
      blocks.push({ type: 'table', header, rows });
      continue;
    }

    // Markdown heading
    const headingMatch = line.match(/^\s*(#{1,6})\s+(.*)$/);
    if (headingMatch) {
      blocks.push({
        type: 'heading',
        level: Math.min(headingMatch[1].length, 3),
        text: headingMatch[2].trim(),
      });
      index += 1;
      continue;
    }

    // Numbered heading ("1. Overview") from the detailed summary format
    const numberedHeading = line.match(/^\s*(\d{1,2})[.)]\s+(.*)$/);
    if (numberedHeading && looksLikeSectionTitle(numberedHeading[2])) {
      blocks.push({ type: 'heading', level: 2, text: numberedHeading[2].trim() });
      index += 1;
      continue;
    }

    // A line that is only a short bold phrase acts as a heading
    const boldHeading = line.trim().match(/^\*\*(.+?)\*\*:?\s*$/);
    if (boldHeading && looksLikeSectionTitle(boldHeading[1])) {
      blocks.push({ type: 'heading', level: 2, text: boldHeading[1].trim() });
      index += 1;
      continue;
    }

    // Blockquote
    if (/^\s*>\s?/.test(line)) {
      const quote = [];
      while (index < lines.length && /^\s*>\s?/.test(lines[index])) {
        quote.push(lines[index].replace(/^\s*>\s?/, ''));
        index += 1;
      }
      blocks.push({ type: 'quote', text: quote.join(' ').trim() });
      continue;
    }

    // Lists (unordered or ordered, with nested indentation)
    const listMatch = line.match(/^(\s*)([-*+•])\s+(.*)$/);
    const orderedMatch = line.match(/^(\s*)(\d{1,3})[.)]\s+(.*)$/);
    if (listMatch || orderedMatch) {
      const ordered = Boolean(orderedMatch);
      const items = [];
      const itemPattern = ordered ? /^(\s*)\d{1,3}[.)]\s+(.*)$/ : /^(\s*)[-*+•]\s+(.*)$/;
      while (index < lines.length) {
        const current = lines[index];
        const item = current.match(itemPattern);
        if (item) {
          const indent = Math.min(Math.floor(item[1].replace(/\t/g, '  ').length / 2), 3);
          items.push({ indent, text: item[2].trim() });
          index += 1;
          continue;
        }
        // Indented continuation line belongs to the previous item, unless it is a
        // differently-marked list item (e.g. an ordered list nested under bullets),
        // which the outer loop parses as its own block.
        if (
          current.trim() &&
          /^\s{2,}/.test(current) &&
          items.length &&
          !/^\s*\d{1,3}[.)]\s+/.test(current)
        ) {
          items[items.length - 1].text = `${items[items.length - 1].text} ${current.trim()}`;
          index += 1;
          continue;
        }
        break;
      }
      blocks.push({ type: 'list', ordered, items });
      continue;
    }

    // Paragraph: consecutive plain lines are joined
    const paragraph = [];
    while (index < lines.length && lines[index].trim()) {
      const next = lines[index];
      if (
        /^\s*(```|#{1,6}\s|\$\$|\\\[|>)/.test(next) ||
        /^(\s*)([-*+•])\s+/.test(next) ||
        /^(\s*)\d{1,3}[.)]\s+/.test(next) ||
        /^\s*([-*_])\s*\1\s*\1/.test(next) ||
        (next.includes('|') && lines[index + 1] && isTableSeparator(lines[index + 1]))
      ) {
        break;
      }
      paragraph.push(next.trim());
      index += 1;
    }

    if (!paragraph.length) {
      index += 1;
      continue;
    }

    const text = paragraph.join(' ');
    const callout = matchCallout(text);
    if (callout) {
      blocks.push({ type: 'callout', label: callout.label, text: callout.text });
    } else {
      blocks.push({ type: 'paragraph', text });
    }
  }

  return blocks;
};

const renderMath = (tex, displayMode, key) => {
  const source = tex.trim();
  try {
    const html = katex.renderToString(source, {
      displayMode,
      throwOnError: true,
      strict: false,
      trust: false,
      output: 'html',
    });
    return (
      <span
        key={key}
        className={displayMode ? 'block' : 'inline-block align-middle'}
        dangerouslySetInnerHTML={{ __html: html }}
      />
    );
  } catch {
    // Invalid TeX is shown as readable text rather than failing the summary.
    return (
      <span
        key={key}
        className="rounded bg-[var(--muted-bg)] px-1 font-mono text-[0.9em] text-[color:var(--text-main)]"
        title="This expression could not be rendered"
      >
        {source}
      </span>
    );
  }
};

const INLINE_PATTERN = /(`[^`\n]+`)|(\*\*[^*\n]+\*\*)|(\[[^\]\n]+\]\((?:https?:\/\/)[^\s)]+\))|(\$(?![\s\d])[^$\n]*[^\s$]\$)|(\\\([^)\n]+\\\))|(\*[^*\n]+\*)/g;

const renderInline = (text) => {
  const nodes = [];
  let lastIndex = 0;
  let key = 0;
  const pattern = new RegExp(INLINE_PATTERN.source, 'g');
  let match = pattern.exec(text);

  while (match) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }

    const token = match[0];
    key += 1;

    if (match[1]) {
      nodes.push(
        <code key={`code-${key}`} className="rounded bg-[var(--muted-bg)] px-1.5 py-0.5 font-mono text-[0.88em]">
          {token.slice(1, -1)}
        </code>
      );
    } else if (match[2]) {
      nodes.push(
        <strong key={`strong-${key}`} className="font-bold">
          {renderInline(token.slice(2, -2))}
        </strong>
      );
    } else if (match[3]) {
      const link = token.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
      nodes.push(
        <a
          key={`link-${key}`}
          href={link[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="underline decoration-[color:var(--accent-hover)] decoration-2 underline-offset-2"
        >
          {link[1]}
        </a>
      );
    } else if (match[4]) {
      nodes.push(renderInlineMath(token.slice(1, -1), `math-${key}`));
    } else if (match[5]) {
      nodes.push(renderInlineMath(token.slice(2, -2), `math-${key}`));
    } else if (match[6]) {
      nodes.push(
        <em key={`em-${key}`} className="italic">
          {renderInline(token.slice(1, -1))}
        </em>
      );
    }

    lastIndex = pattern.lastIndex;
    match = pattern.exec(text);
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }

  return nodes;
};

const renderInlineMath = (tex, key) => renderMath(tex, false, key);

const headingClasses = {
  1: 'mt-8 mb-3 text-2xl font-bold leading-tight tracking-tight text-[color:var(--text-main)] md:text-[1.75rem]',
  2: 'mt-8 mb-3 border-b border-[color:var(--border-main)] border-opacity-10 pb-2 text-xl font-bold leading-snug tracking-tight text-[color:var(--text-main)]',
  3: 'mt-6 mb-2 text-[0.78rem] font-bold uppercase tracking-[0.14em] text-[color:var(--text-main)] opacity-60',
};

const renderBlock = (block, blockIndex) => {
  switch (block.type) {
    case 'heading':
      return (
        <h3
          key={blockIndex}
          className={headingClasses[block.level]}
          style={{ fontFamily: 'Outfit, sans-serif', marginTop: blockIndex === 0 ? 0 : undefined }}
        >
          {renderInline(block.text)}
        </h3>
      );
    case 'paragraph':
      return (
        <p key={blockIndex} className="mb-4 text-[1.02rem] leading-[1.85] text-[color:var(--text-main)] opacity-90">
          {renderInline(block.text)}
        </p>
      );
    case 'callout':
      return (
        <aside
          key={blockIndex}
          className="my-5 rounded-xl border border-[color:var(--border-main)] border-opacity-15 bg-[var(--bg-surface)] px-4 py-3"
        >
          <p className="summary-doc__accent mb-0.5 text-lg leading-none text-[color:var(--text-main)]">{block.label}</p>
          <p className="text-[0.98rem] leading-[1.75] text-[color:var(--text-main)]">{renderInline(block.text)}</p>
        </aside>
      );
    case 'list':
      return block.ordered ? (
        <ol
          key={blockIndex}
          className="mb-5 list-decimal space-y-2 pl-6 text-[1.01rem] leading-[1.75] text-[color:var(--text-main)] marker:font-semibold marker:text-[color:var(--text-main)] marker:opacity-50"
        >
          {block.items.map((item, itemIndex) => (
            <li key={itemIndex} style={{ marginLeft: `${item.indent * 0.85}rem` }}>
              {renderInline(item.text)}
            </li>
          ))}
        </ol>
      ) : (
        <ul key={blockIndex} className="mb-5 space-y-2 text-[1.01rem] leading-[1.75] text-[color:var(--text-main)]">
          {block.items.map((item, itemIndex) => (
            <li key={itemIndex} className="relative pl-5" style={{ marginLeft: `${item.indent * 0.85}rem` }}>
              <span
                aria-hidden="true"
                className="absolute left-0 top-[0.72em] h-[5px] w-[5px] rounded-full bg-[var(--text-main)] opacity-35"
              />
              {renderInline(item.text)}
            </li>
          ))}
        </ul>
      );
    case 'table':
      return (
        <div key={blockIndex} className="my-6 overflow-x-auto">
          <table className="w-full border-collapse text-left text-[0.95rem]">
            <thead>
              <tr>
                {block.header.map((cell, cellIndex) => (
                  <th
                    key={cellIndex}
                    className="border-b border-[color:var(--border-main)] pb-2 pr-5 text-[0.72rem] font-bold uppercase tracking-[0.1em] text-[color:var(--text-main)] opacity-70"
                  >
                    {renderInline(cell)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {block.header.map((_, cellIndex) => (
                    <td
                      key={cellIndex}
                      className="border-b border-[color:var(--border-main)] border-opacity-10 py-2.5 pr-5 align-top leading-relaxed text-[color:var(--text-main)]"
                    >
                      {renderInline(row[cellIndex] || '')}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case 'math':
      return (
        <figure
          key={blockIndex}
          className="my-6 rounded-xl border border-[color:var(--border-main)] border-opacity-15 bg-[var(--bg-surface)] px-5 py-4 text-center"
        >
          <div className="overflow-x-auto text-[color:var(--text-main)]">{renderMath(block.tex, true, `math-block-${blockIndex}`)}</div>
          <figcaption className="summary-doc__accent mt-1 text-base leading-none text-[color:var(--text-main)] opacity-45">
            formula
          </figcaption>
        </figure>
      );
    case 'quote':
      return (
        <blockquote
          key={blockIndex}
          className="my-5 border-l border-[color:var(--accent-hover)] pl-4 text-[1rem] italic leading-[1.75] text-[color:var(--text-main)] opacity-80"
        >
          {renderInline(block.text)}
        </blockquote>
      );
    case 'code':
      return (
        <pre
          key={blockIndex}
          className="my-5 overflow-x-auto rounded-xl bg-[var(--text-main)] p-4 text-sm leading-relaxed text-[color:var(--bg-main)]"
        >
          <code>{block.text}</code>
        </pre>
      );
    case 'rule':
      return <hr key={blockIndex} className="my-8 h-px border-0 bg-[var(--text-main)] opacity-10" />;
    default:
      return null;
  }
};

const SummaryDocument = ({ content }) => {
  const blocks = useMemo(() => parseBlocks(content), [content]);

  if (!content || !content.trim()) {
    return <p className="text-[color:var(--text-main)] opacity-70">No summary content is available for this document.</p>;
  }

  return (
    <article className="summary-doc mx-auto w-full max-w-[68ch]">
      <p className="summary-doc__accent -mb-1 text-xl leading-none text-[color:var(--text-main)] opacity-40">study notes</p>
      {blocks.map(renderBlock)}
    </article>
  );
};

export default SummaryDocument;
