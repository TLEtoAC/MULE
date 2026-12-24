import { Clapperboard, Flag, GraduationCap, LifeBuoy, LockKeyhole, MessageSquareWarning, ScanSearch, ShieldAlert, ShieldCheck, Siren } from 'lucide-react';

// One list drives the Safety hub cards, its side menu and the Overview teaser.
// The first two are the starting points and get large cards.
export const TOOLS = [
  { id: 'check', title: 'Am I being scammed?', blurb: 'Tell us what is happening and get a clear answer: stop, verify or no signs found.', icon: ShieldAlert },
  { id: 'cases', title: 'Real-life scam cases', blurb: 'Step into nine stories, decide what you would do and see how our checks catch them.', icon: Clapperboard },
  { id: 'pay', title: 'Check before you pay', blurb: 'Look up a UPI ID or number and confirm the payee name.', icon: ShieldCheck },
  { id: 'message', title: 'Message & link check', blurb: 'Paste an SMS, WhatsApp message or link to spot scams.', icon: MessageSquareWarning },
  { id: 'report', title: 'Report a scam', blurb: 'Warn others and build an evidence pack for police or bank.', icon: Flag },
  { id: 'account', title: 'Is my account safe?', blurb: 'Check your statement for misuse and see your spending.', icon: ScanSearch },
  { id: 'quiz', title: 'Daily scam quiz', blurb: 'Learn to spot scams in one minute a day.', icon: GraduationCap },
  { id: 'recovery', title: 'Recovery tracker', blurb: 'Track every step after losing money.', icon: LifeBuoy },
  { id: 'help', title: 'Emergency help', blurb: 'Digital arrest calls, lost phone, frozen account.', icon: Siren },
  { id: 'privacy', title: 'Privacy', blurb: 'What we store and your rights.', icon: LockKeyhole },
];
