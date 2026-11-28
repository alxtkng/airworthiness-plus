const $ = id => document.getElementById(id);
const initialHistory = [
    {event:'Plan Accepted', actor:'Audit record · 30 September 2026', note:'Monthly performance review and aircraft hold agreed.'},
    {event:'Finding Raised', actor:'Audit record · 23 September 2026', note:'Three release certificates were sent late.'}
];
let role = 'owner', state = 'open', evidence = '', reason = '', history = [...initialHistory];
const statusText = {open:'Open', pending:'Awaiting Verification', closed:'Closed', reopened:'Reopened'};
const sampleEvidence = 'Illustrative records OCT-26-CRS-REVIEW and RELEASE-RECEIPT-REGISTER. Monthly review logged. The handover checklist now records certificate receipt before the aircraft hold is lifted.';
function error(input, message, text) {
    message.hidden = !text;
    if (text) { message.textContent = text; input.setAttribute('aria-invalid', 'true'); input.focus(); }
    else input.removeAttribute('aria-invalid');
}
function render() {
    $('owner-tab').setAttribute('aria-pressed', String(role === 'owner'));
    $('verifier-tab').setAttribute('aria-pressed', String(role === 'verifier'));
    $('finding-status').dataset.state = state;
    $('finding-status').textContent = statusText[state];
    $('owner-area').hidden = role !== 'owner';
    $('verifier-area').hidden = role !== 'verifier';
    $('owner-form').hidden = !['open','reopened'].includes(state);
    $('owner-wait').hidden = !$('owner-form').hidden;
    $('owner-next').hidden = state !== 'pending';
    $('owner-wait').textContent = state === 'closed' ? 'The verifier closed this finding.' : 'Your evidence has been sent. The finding remains awaiting verification.';
    $('verifier-form').hidden = !['pending','closed'].includes(state);
    $('verifier-wait').textContent = {
        open:'The action owner has yet to send implementation evidence.',
        pending:'Independent Auditor · Review the owner’s evidence before deciding.',
        closed:'Independent Auditor · Reopen if new evidence calls the decision into question.',
        reopened:'The finding has returned to the action owner.'
    }[state];
    const closeInput = document.querySelector('[value="closed"]');
    closeInput.closest('label').hidden = state === 'closed';
    closeInput.disabled = state === 'closed';
    $('handover').hidden = !evidence && !reason;
    $('handover-title').textContent = reason ? 'Verifier’s Decision' : 'Evidence Submitted by Action Owner';
    $('handover-body').textContent = reason || evidence;
    $('previous-evidence').hidden = !reason || !evidence;
    $('previous-evidence-text').textContent = evidence;
    const entries = history.map(entry => {
        const row = document.createElement('li');
        for (const [i, text] of [entry.event, entry.actor, entry.note].entries()) {
            const cell = document.createElement(i === 0 ? 'strong' : 'span');
            if (i === 1) cell.className = 'small';
            cell.textContent = text;
            row.append(cell);
        }
        return row;
    });
    $('history-entries').replaceChildren(...entries);
}
function view(next, focus = false) {
    role = next; render();
    if (focus) $('corrective-action').focus();
}
$('owner-tab').addEventListener('click',()=>view('owner'));
$('verifier-tab').addEventListener('click',()=>view('verifier'));
$('go-verifier').addEventListener('click',()=>view('verifier',true));
$('use-example').addEventListener('click',()=>{
    $('evidence-text').value = sampleEvidence;
    error($('evidence-text'),$('owner-error'),'');
    $('evidence-text').focus();
});
$('owner-form').addEventListener('submit', e => {
    e.preventDefault();
    const input = $('evidence-text'), text = input.value.trim();
    if (!text) {error(input,$('owner-error'),'Enter implementation evidence before sending.'); return;}
    error(input,$('owner-error'),'');
    evidence = text;
    reason = '';
    state = 'pending';
    history.unshift({event:'Implementation Submitted', actor:'Compliance Monitoring Manager · Sample',note:evidence});
    $('verifier-form').reset();
    error($('verification-note'),$('verifier-error'),'');
    render(); $('go-verifier').focus();
});
$('verifier-form').addEventListener('submit', e => {
    e.preventDefault();
    const decision = new FormData(e.currentTarget).get('decision');
    const input = $('verification-note'), text = input.value.trim();
    if (!decision) {
        $('verifier-error').textContent = 'Choose a verification decision.';
        $('verifier-error').hidden = false;
        e.currentTarget.querySelector('input:not(:disabled)').focus();
        return;
    }
    if (!text) {error(input,$('verifier-error'),'Enter what you verified or why the finding needs to reopen.'); return;}
    error(input,$('verifier-error'),'');
    reason = (decision === 'closed' ? 'Closed. ' : 'Reopened. ') + text;
    state = decision;
    history.unshift({event:'Finding '+statusText[state], actor:'Independent Auditor · Sample', note:text});
    e.currentTarget.reset(); render(); $('corrective-action').focus();
});
$('reset').addEventListener('click',()=>{
    role='owner'; state='open'; evidence=''; reason=''; history=[...initialHistory];
    $('owner-form').reset(); $('verifier-form').reset();
    error($('evidence-text'),$('owner-error'),''); error($('verification-note'),$('verifier-error'),'');
    render(); $('owner-tab').focus();
});
render();
