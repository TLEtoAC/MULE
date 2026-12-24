import { useEffect, useState } from 'react';
import { Consent, ErrorText, Help, button, ghost, input, panel } from './ui';
import { call } from './api';

const categories = {
  job: 'Fake job or task scam', investment: 'Investment or trading scam', kyc: 'Fake KYC or account block',
  digital_arrest: 'Digital arrest or fake police', prize: 'Lottery, prize or cashback', shopping: 'Fake shop or seller',
  loan: 'Loan app or loan fee', courier: 'Courier or customs', bill: 'Electricity or bill',
  mule_recruitment: 'Asked to rent or lend a bank account', other: 'Other',
};
const empty = { identifier: '', category: 'job', incidentDate: '', description: '', amount: '', transactionId: '' };

export default function ReportScam() {
  const [form, setForm] = useState(empty);
  const [consent, setConsent] = useState(false);
  const [images, setImages] = useState([]);
  const [saved, setSaved] = useState(null);
  const [error, setError] = useState('');
  const set = key => e => setForm({ ...form, [key]: e.target.value });
  useEffect(() => () => images.forEach(i => URL.revokeObjectURL(i.url)), [images]);

  async function submit(e) {
    e.preventDefault();
    setError('');
    try {
      const { identifier, category, incidentDate, description } = form;
      setSaved(await call('/reports', { json: { identifier, category, incidentDate, description, consent } }));
    } catch (err) { setError(err.message); }
  }
  async function remove() {
    try { await call('/reports/' + saved.id, { method: 'DELETE', json: { deleteToken: saved.deleteToken } });
      setSaved({ ...saved, deleted: true }); }
    catch (err) { setError(err.message); }
  }
  function attach(e) {
    setImages([...images, ...[...e.target.files].slice(0, 6).map(f => ({ name: f.name, url: URL.createObjectURL(f) }))]);
  }

  return <div className="space-y-6">
    <div className={panel + ' border-red-400/40'}>
      <p className="text-lg font-semibold">Lost money? Act within the first hour.</p>
      <p className="text-gray-300 mt-1">Call <a href="tel:1930" className="text-[#6FFAFF] font-semibold">1930</a> and file at
        {' '}<a href="https://cybercrime.gov.in" target="_blank" rel="noreferrer" className="text-[#6FFAFF]">cybercrime.gov.in</a>.
        Tell your bank within 3 working days to keep your liability at zero under RBI rules.</p>
    </div>
    {!saved ? <form onSubmit={submit} className={panel + ' grid md:grid-cols-2 gap-4'}>
      <label className="md:col-span-2">Scammer's UPI ID, mobile number, account number or website
        <input className={input + ' mt-2'} value={form.identifier} onChange={set('identifier')} required />
      </label>
      <label>What kind of scam?
        <select className={input + ' mt-2'} value={form.category} onChange={set('category')}>
          {Object.entries(categories).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select>
      </label>
      <label>When did it happen?
        <input type="date" className={input + ' mt-2'} value={form.incidentDate} onChange={set('incidentDate')} />
      </label>
      <label className="md:col-span-2">What happened? (don't include your own name, number or account)
        <textarea className={input + ' mt-2'} rows="4" maxLength="1000" value={form.description} onChange={set('description')} />
      </label>
      <div className="md:col-span-2"><Consent checked={consent} onChange={setConsent}>
        I agree that this report is stored for up to 1 year to warn others. The ID is stored only as a code,
        and numbers or emails in my description are removed.</Consent></div>
      <div className="md:col-span-2"><button className={button} disabled={!consent}>Submit report</button></div>
    </form> : <div className={panel + ' space-y-3'}>
      {saved.deleted ? <p>Your report was deleted.</p> : <>
        <p className="text-lg font-semibold">{saved.message}</p>
        <p>Delete code: <code className="bg-black px-2 py-1 rounded">{saved.deleteToken}</code></p>
        <div className="flex gap-3 flex-wrap">
          <button className={ghost} onClick={remove}>Delete my report</button>
          <button className={ghost} onClick={() => { setSaved(null); setForm(empty); setConsent(false); }}>Report another</button>
        </div>
      </>}
      <Help help={saved.help} />
    </div>}
    <ErrorText message={error} />

    <section className={panel + ' space-y-4'}>
      <h3 className="text-lg font-semibold">Evidence pack for police or bank</h3>
      <p className="text-gray-300 text-sm">Collects your details and screenshots into one page you can save as PDF.
        This stays on your device and is never uploaded.</p>
      <div className="grid md:grid-cols-2 gap-4">
        <label>Amount lost (₹)<input className={input + ' mt-2'} type="number" min="0" value={form.amount} onChange={set('amount')} /></label>
        <label>Transaction / UTR number<input className={input + ' mt-2'} value={form.transactionId} onChange={set('transactionId')} /></label>
      </div>
      <input type="file" accept="image/*" multiple onChange={attach} aria-label="Add screenshots" />
      <button className={ghost} onClick={() => window.print()}>Save evidence as PDF</button>
    </section>

    <div className="print-area hidden print:block">
      <h1>Cyber fraud evidence summary</h1>
      <p>Prepared on {new Date().toLocaleDateString('en-IN')}</p>
      <table><tbody>
        {[['Scammer ID', form.identifier], ['Scam type', categories[form.category]], ['Date', form.incidentDate],
          ['Amount lost', form.amount && '₹' + form.amount], ['Transaction / UTR', form.transactionId],
          ['What happened', form.description]].map(([k, v]) => <tr key={k}><th>{k}</th><td>{v || '—'}</td></tr>)}
      </tbody></table>
      {images.map(i => <figure key={i.url}><img src={i.url} alt={i.name} /><figcaption>{i.name}</figcaption></figure>)}
      <p>Report at cybercrime.gov.in or call 1930.</p>
    </div>
  </div>;
}
