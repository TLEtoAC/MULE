import assert from 'node:assert/strict';
import test from 'node:test';
import { riskLevel, splitReport } from './report.js';

const titles = text => splitReport(text).map(s => s.title);
const all = ['Summary', 'Account role in chain', 'Suspicious indicators', 'Network description', 'Risk level', 'Potential legal issues'];
const draft = heading => ['Summary', 'Account Role in Chain', 'Suspicious Indicators', 'Network Description', 'Risk Level', 'Potential Legal Issues for Human Review']
  .map((t, i) => heading(i + 1, t) + `\nbody ${i + 1}`).join('\n\n');

test('finds every section in common heading styles', () => {
  for (const style of [(n, t) => `${n}. ${t}`, (n, t) => `**${n}. ${t}**`, (n, t) => `### ${n}. ${t}`, (n, t) => `## **${n}. ${t}:**`, (n, t) => `**${n}.** **${t}**`])
    assert.deepEqual(titles(draft(style)), all, style(1, 'X'));
});
test('accepts the older legal title', () => assert.deepEqual(titles('6. Legal Violations\nx'), ['Potential legal issues']));
test('keeps numbered points inside their section', () => {
  const parts = splitReport('**3. Suspicious Indicators**\n1. Fast transfers\n2. Summary of flows is odd\n**4. Network Description**\nok');
  assert.equal(parts[0].body, '1. Fast transfers\n2. Summary of flows is odd');
});
test('never drops text', () => {
  assert.deepEqual(splitReport('Intro\n1. Summary\nx').map(s => s.body), ['Intro', 'x']);
  assert.equal(splitReport('No headings here')[0].body, 'No headings here');
});
test('reads the stated risk level only', () => {
  const level = text => riskLevel(splitReport(text));
  assert.equal(level('5. Risk Level: High'), 'HIGH');
  assert.equal(level('**5. Risk Level**\n**Medium** – because'), 'MEDIUM');
  assert.equal(level('5. Risk Level (Low/Medium/High with justification)\nRisk level is Low'), 'LOW');
  assert.equal(level('5. Risk Level\nThis is not a high concern'), null);
});
