import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import SummaryDocument from './SummaryDocument';

const MATH_SUMMARY = `## Quadratic Equations

**Definition:** A quadratic equation can be written as \\(ax^2 + bx + c = 0\\).

The formula is:

$$x = \\frac{-b \\pm \\sqrt{b^2 - 4ac}}{2a}$$

- The discriminant is $\\Delta = b^2 - 4ac$.
- If $\\Delta > 0$ there are two real roots.

1. Write the equation in standard form.
2. Substitute the coefficients.
`;

const BROKEN_MATH_SUMMARY = `### Rearranging formulas

Use the rule $$\\frac{a}{$$ to move a term.

- Keep both sides balanced.
`;

const HISTORY_SUMMARY = `1. Overview
The Industrial Revolution began in Britain in the 18th century.

2. Key concepts and definitions
**Enclosure:** Consolidating open fields into private farms.

3. Key facts
- Coal and iron became the main fuels.
- Steam engines powered factories.

4. Examples from the document
The textile industry moved into mills.

5. Formulas or processes
Not covered in this document.

6. Revision checklist
1. Recall two causes of industrial growth.
2. Explain the role of steam power.
`;

const SCIENCE_SUMMARY = `## Photosynthesis

Photosynthesis converts light energy into chemical energy.

| Input | Output |
| --- | --- |
| Carbon dioxide | Glucose |
| Water | Oxygen |

**Example:** A leaf exposed to sunlight produces oxygen.

- Chlorophyll absorbs light.
- Glucose is stored as starch.
`;

const textOf = (html) => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

describe('SummaryDocument study notes rendering', () => {
  it('renders mathematics with KaTeX and preserves formulas', () => {
    const html = renderToStaticMarkup(<SummaryDocument content={MATH_SUMMARY} />);
    expect(html).toContain('katex');
    expect(html).toContain('Quadratic Equations');
    expect(html).not.toContain('<table');
    expect(html).toContain('<ol');
    expect(html).toContain('summary-doc__accent');
    expect(textOf(html)).not.toContain('**');
    expect(textOf(html)).not.toContain('##');
    expect(textOf(html)).not.toContain('\\frac');
  });

  it('falls back to readable text for invalid mathematics', () => {
    const html = renderToStaticMarkup(<SummaryDocument content={BROKEN_MATH_SUMMARY} />);
    expect(html).not.toContain('katex-error');
    expect(textOf(html)).toContain('\\frac{a}{');
    expect(html).toContain('Rearranging formulas');
  });

  it('renders history summaries as headings, callouts and numbered lists', () => {
    const html = renderToStaticMarkup(<SummaryDocument content={HISTORY_SUMMARY} />);
    expect(html).toContain('<h3');
    expect(html).toContain('<ol');
    expect(html).toContain('<li');
    expect(textOf(html)).toContain('Enclosure');
    expect(textOf(html)).not.toMatch(/[#*]{2}/);
  });

  it('renders science summaries with a real table', () => {
    const html = renderToStaticMarkup(<SummaryDocument content={SCIENCE_SUMMARY} />);
    expect(html).toContain('<table');
    expect(html).toContain('<th');
    expect(html).toContain('<td');
    expect(textOf(html)).toContain('Carbon dioxide');
    expect(textOf(html)).not.toContain('|');
  });

  it('keeps bold text inside callouts intact', () => {
    const html = renderToStaticMarkup(
      <SummaryDocument content={'Definition: **Kinetic energy** is the energy of motion.'} />
    );
    expect(html).toContain('<strong');
    expect(textOf(html)).not.toContain('**');
  });

  it('keeps previously saved plain-text summaries readable', () => {
    const legacy = 'Plants make food from light. Glucose and oxygen are produced.';
    const html = renderToStaticMarkup(<SummaryDocument content={legacy} />);
    expect(textOf(html)).toContain('Plants make food from light.');
    expect(html).toContain('<p');
  });

  it('never emits raw HTML from the summary text', () => {
    const html = renderToStaticMarkup(
      <SummaryDocument content={'<img src=x onerror="alert(1)"> and <b>bold</b> and <script>alert(2)</script>'} />
    );
    expect(html).not.toContain('<img');
    expect(html).not.toContain('<script');
    expect(html).toContain('&lt;script&gt;');
  });
});
