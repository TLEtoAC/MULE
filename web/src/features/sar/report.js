// Splits an AI-written draft into its numbered sections. The prompt in SAR/ragv3.py sets the titles.
const SECTIONS = [
  ['Summary', 'summary'], ['Account role in chain', 'account role(?: in (?:the )?chain)?'],
  ['Suspicious indicators', 'suspicious indicators'], ['Network description', 'network description'],
  ['Risk level', 'risk level'], ['Potential legal issues', '(?:potential )?legal (?:issues|violations)(?: for human review)?'],
].map(([title, words]) => [title, new RegExp(`^\\s*(?:#{1,6})?[\\s*]*\\d+\\s*[.)][\\s*]*${words}\\s*(?=$|[*:(.\\u2013\\u2014-])(.*)$`, 'i')]);

/** Returns [{ title, body }]. Text before the first heading is kept under "Draft", so nothing is hidden. */
export function splitReport(text) {
  const parts = [{ title: 'Draft', lines: [] }];
  let next = 0;
  for (const line of String(text || '').split('\n')) {
    // Only later titles count, so numbered points inside a section stay where they are.
    const found = SECTIONS.findIndex(([, pattern], i) => i >= next && pattern.test(line));
    if (found < 0) { parts.at(-1).lines.push(line); continue; }
    const rest = line.match(SECTIONS[found][1])[1].replace(/^\s*\(low\/medium\/high[^)]*\)/i, '').replace(/^[\s*:.\u2013\u2014-]+/, '');
    parts.push({ title: SECTIONS[found][0], lines: rest ? [rest] : [] });
    next = found + 1;
  }
  return parts.map(({ title, lines }) => ({ title, body: lines.join('\n').trim() })).filter(p => p.body);
}

/** The level written in the draft, or null when it does not state one clearly. */
export function riskLevel(sections) {
  const body = sections.find(s => s.title === 'Risk level')?.body.replace(/[*_#]/g, '') || '';
  const match = body.match(/^\W*(?:(?:overall )?risk(?: level)?\W+(?:is )?)?(high|medium|low)\b/i);
  return match ? match[1].toUpperCase() : null;
}
