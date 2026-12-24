import { panel } from './ui';

const link = (href, text) => <a href={href} target="_blank" rel="noreferrer" className="text-[#6FFAFF]">{text}</a>;

const GUIDES = [
  {
    id: 'arrest', title: 'On a "digital arrest" call right now?', urgent: true, steps: [
      'Hang up. There is no such thing as a digital arrest in Indian law.',
      'Police, CBI, ED, customs, TRAI and courts never demand money, or ask you to stay on a video call.',
      'Do not transfer money to "verify" or "secure" your funds.',
      <>Call {link('tel:1930', '1930')} or report at {link('https://cybercrime.gov.in', 'cybercrime.gov.in')}, and tell a family member.</>,
    ],
  },
  {
    id: 'lost', title: 'Lost your phone?', steps: [
      'Call your bank\'s official helpline to block UPI, net banking and cards.',
      'Ask your mobile operator to block the SIM and issue a replacement.',
      <>Block the phone on {link('https://www.sancharsaathi.gov.in', 'Sanchar Saathi (CEIR)')} using its IMEI number.</>,
      'Change your email and banking passwords from another device.',
      'File a police report for lost or stolen phone; you may need it for the bank and the operator.',
    ],
  },
  {
    id: 'frozen', title: 'Bank account frozen?', steps: [
      'Visit or call your branch and ask in writing why the account is frozen and which agency asked for it.',
      'Most freezes follow a police or cybercrime complaint about money that passed through your account.',
      'Contact that police station or cyber cell with your ID and statement, and explain where the money came from.',
      'Keep proof of genuine transactions: invoices, chats and salary slips.',
      <>If the bank does not reply within 30 days, complain to the {link('https://cms.rbi.org.in', 'RBI Ombudsman')}.</>,
    ],
  },
  {
    id: 'mule', title: 'Someone wants to use your bank account?', steps: [
      'Refuse. Receiving and forwarding money for others is how criminals launder stolen money.',
      'People who do this are called money mules. Their accounts get frozen and they can face criminal charges.',
      'Never share your account, debit card, UPI PIN, SIM or net banking login, even for a "commission" or a "job".',
      'If you already did, stop now, tell your bank and report it at cybercrime.gov.in. Coming forward early helps.',
    ],
  },
  {
    id: 'paid', title: 'Just paid a scammer?', urgent: true, steps: [
      <>Call {link('tel:1930', '1930')} immediately. The first hour gives the best chance to freeze the money.</>,
      <>File a complaint at {link('https://cybercrime.gov.in', 'cybercrime.gov.in')} and note the acknowledgement number.</>,
      'Tell your bank the same day and ask for a complaint number.',
      'If someone took the money without your approval, and neither you nor the bank was at fault, RBI rules give you zero liability when you report in time: 5 calendar days for payments from 1 January 2027, or 3 working days for earlier ones.',
      'If you were tricked into paying, zero liability may not apply. Report anyway: for payments from 1 January 2027, RBI has a one-time compensation for some losses up to ₹50,000. It needs a report to both your bank and 1930 within 5 calendar days. Ask your bank if you qualify.',
      'Use the Report tab to warn others and the Recovery tab to track your case.',
    ],
  },
];

export function Guides() {
  return <div className="grid md:grid-cols-2 gap-4">
    {GUIDES.map(g => <section key={g.id} className={panel + (g.urgent ? ' border-red-400/40' : '')}>
      <h3 className="text-lg font-semibold mb-3">{g.title}</h3>
      <ol className="list-decimal ml-5 space-y-2 text-gray-300">{g.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
    </section>)}
  </div>;
}

export function Privacy() {
  return <section className={panel + ' space-y-3 text-gray-300 max-w-3xl'}>
    <h3 className="text-lg font-semibold text-white">Privacy notice</h3>
    <p>We follow India's Digital Personal Data Protection Act, 2023.</p>
    <ul className="list-disc ml-5 space-y-2">
      <li><b>What we keep:</b> only what you choose to submit in a report, dispute or recovery case, after you agree.
        UPI IDs, numbers and accounts are stored as one-way codes, not as text. Numbers and emails in descriptions are removed.</li>
      <li><b>What we don't keep:</b> messages and links you check, and statements you upload. These are checked in memory and discarded.</li>
      <li><b>Why:</b> to warn other people about scams and help you track your own case. Nothing is sold or used for advertising.</li>
      <li><b>How long:</b> up to 1 year, then deleted automatically.</li>
      <li><b>Your rights:</b> delete your report with its delete code, delete your recovery case at any time, and dispute
        reports about an ID you own.</li>
      <li><b>Fairness:</b> lookups show how often something was reported by the public. They never claim a person is a
        criminal, and they never show any bank's internal monitoring results.</li>
    </ul>
  </section>;
}
