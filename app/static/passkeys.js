// Passkeys in the browser: Face ID, a fingerprint or a key. The server side is app/pages/accounts.py.
// window.passkeys = {supported, add(name), signIn()}. Both give {ok, error}; error is '' when somebody just closed the window.
(() => {
  const supported = !!(window.PublicKeyCredential && navigator.credentials?.create);
  const bytes = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0)).buffer;
  const text = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const some = list => (list || []).map(x => ({...x, id: bytes(x.id)}));
  // By hand, because toJSON() does not work with every password manager
  function told(c) { const out = {id: c.id, rawId: text(c.rawId), type: c.type, clientExtensionResults: c.getClientExtensionResults(), response: {}};
    for (const x of ['clientDataJSON', 'attestationObject', 'authenticatorData', 'signature', 'userHandle']) if (c.response[x]) out.response[x] = text(c.response[x]);
    return out }
  const send = (to, body) => fetch(to, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  async function run(ask, make, answer, more) {
    try { const r = await send(ask), o = await r.json(); if (!r.ok) return o;
      return await (await send(answer, {...more, credential: told(await make(o))})).json() }
    catch (e) { return {ok: false, error: e.name === 'NotAllowedError' || e.name === 'AbortError' ? '' : e.name === 'InvalidStateError' ? 'This device has a passkey already.' : 'That did not work. Your password still does.'} } }
  window.passkeys = {supported,
    add: name => run('/passkeys/new', o => navigator.credentials.create({publicKey: {...o, challenge: bytes(o.challenge), user: {...o.user, id: bytes(o.user.id)}, excludeCredentials: some(o.excludeCredentials)}}), '/passkeys/add', {name}),
    signIn: () => run('/passkeys/ask', o => navigator.credentials.get({publicKey: {...o, challenge: bytes(o.challenge), allowCredentials: some(o.allowCredentials)}}), '/passkeys/sign-in')};
})();
