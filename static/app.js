const $ = (id) => document.getElementById(id);
let token = localStorage.getItem('twiggy_token') || '';
let conversationId = localStorage.getItem('twiggy_conversation') || '';
let signupMode = true;
let profile = null;
let spokenReplies = false;

function authHeaders() { return { Authorization: `Bearer ${token}` }; }
function showApp() { $('welcome').classList.add('hidden'); $('app').classList.remove('hidden'); loadProfile(); loadCart(); }
function money(value) { return `₹${Number(value || 0).toLocaleString('en-IN')}`; }

async function jsonRequest(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { ...authHeaders(), ...(options.headers || {}) } });
  if (!response.ok) { let detail = `${response.status} ${response.statusText}`; try { detail = (await response.json()).detail || detail; } catch {} throw new Error(detail); }
  return response.json();
}

function setMode(isSignup) {
  signupMode = isSignup;
  $('signup-tab').classList.toggle('active', isSignup); $('login-tab').classList.toggle('active', !isSignup);
  $('profile-fields').classList.toggle('hidden', !isSignup); $('name-wrap').classList.toggle('hidden', !isSignup);
  $('auth-submit').textContent = isSignup ? 'Create account' : 'Log in';
}
$('signup-tab').onclick = () => setMode(true); $('login-tab').onclick = () => setMode(false);

$('auth-form').addEventListener('submit', async (event) => {
  event.preventDefault(); $('auth-error').textContent = '';
  const body = { email: $('email').value, password: $('password').value };
  try {
    let result;
    if (signupMode) {
      Object.assign(body, { name: $('name').value || 'Guest', city: $('city').value, diet: $('diet').value, allergens: $('allergens').value.split(',').map(x => x.trim()).filter(Boolean), budget: Number($('budget').value), address: $('address').value || 'City centre' });
      result = await fetch('/api/auth/signup', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    } else result = await fetch('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (!result.ok) throw new Error((await result.json()).detail || 'Could not sign in');
    token = (await result.json()).token; localStorage.setItem('twiggy_token', token); showApp();
  } catch (error) { $('auth-error').textContent = error.message; }
});

$('demo-button').onclick = async () => {
  try {
    const response = await fetch('/api/eval/token', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ diet: $('diet').value, allergens: $('allergens').value.split(',').map(x => x.trim()).filter(Boolean), city: $('city').value, budget: Number($('budget').value) || 500 }) });
    if (!response.ok) throw new Error('Could not start demo'); token = (await response.json()).token; localStorage.setItem('twiggy_token', token); showApp();
  } catch (error) { $('auth-error').textContent = error.message; }
};

async function loadProfile() {
  try { profile = await jsonRequest('/api/profile'); $('greeting').textContent = profile.name || 'friend'; $('profile-summary').innerHTML = `<b>${escapeHtml(profile.city)}</b><br>${escapeHtml(profile.diet)} · ${profile.allergens.length ? profile.allergens.map(escapeHtml).join(', ') : 'no allergies listed'}<br>Budget ${money(profile.budget)}`; }
  catch (e) { if (e.message.includes('401')) logout(); }
}
async function loadCart() {
  try {
    const cart = await jsonRequest('/api/cart'); $('cart-count').textContent = cart.items.reduce((n, x) => n + x.quantity, 0); $('cart-total').textContent = money(cart.total); $('preview-button').disabled = !cart.items.length;
    const recent = cart.recent_orders?.length ? `<div class="recent-orders"><b>Recent orders</b>${cart.recent_orders.map(x => `<div>#${x.order_id} · ${x.status} · ${money(x.total)}</div>`).join('')}</div>` : '';
    $('cart-items').innerHTML = (cart.items.length ? cart.items.map(x => `<div class="cart-line"><div><strong>${escapeHtml(x.name)}</strong><span>${x.quantity} × ${money(x.price_each)}</span></div><b>${money(x.subtotal)}</b></div>`).join('') : '<p class="empty">Your cart is waiting for something delicious.</p>') + recent;
  } catch (e) { console.error(e); }
}
function escapeHtml(value) { return String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function addMessage(text, who) { const node = document.createElement('div'); node.className = `bubble ${who === 'user' ? 'user-bubble' : 'genie-bubble'}`; node.textContent = text; $('messages').append(node); $('messages').scrollTop = $('messages').scrollHeight; return node; }
function renderPreview(result, acknowledged = false) {
  if (!result || result.error || result.total == null) return;
  $('preview-content').innerHTML = `<h3>${escapeHtml(result.restaurant || 'Your order')}</h3><p>${result.items.map(x => `${x.quantity} × ${escapeHtml(x.name)}`).join('<br>')}<br><br><b>${money(result.total)}</b> · about ${result.eta_minutes} min</p>${result.warning ? `<p class="warning-copy">${escapeHtml(result.warning)}</p>` : ''}<div class="receipt">${(result.checks || []).map(x => `<div class="receipt-row"><span>${x.passed ? '✓' : '!'}</span><div><b>${escapeHtml(x.rule.replaceAll('_',' '))}</b><small>${escapeHtml(x.detail)}</small></div></div>`).join('')}</div>`;
  const blocked = (result.warning || '').startsWith('Preview blocked by:'); const needsAck = !acknowledged && (result.warning || '').startsWith('Total exceeds the default budget'); $('confirm-button').disabled = blocked; $('confirm-button').textContent = needsAck ? 'Acknowledge and preview again' : 'Confirm order';
  $('preview-card').classList.remove('hidden');
}
async function sendMessage(message) {
  if (!message.trim()) return;
  addMessage(message, 'user'); $('trace').classList.remove('hidden'); $('trace-items').innerHTML = '<div class="trace-row">Checking your request…</div>';
  let replyNode = null; $('message').value = '';
  try {
    const response = await fetch('/api/chat', { method: 'POST', headers: { ...authHeaders(), 'Content-Type': 'application/json' }, body: JSON.stringify({ message, conversation_id: conversationId || null }) });
    if (!response.ok) throw new Error((await response.json()).detail || 'Chat request failed');
    const reader = response.body.getReader(), decoder = new TextDecoder(); let buffer = '';
    while (true) {
      const { value, done } = await reader.read(); if (done) break; buffer += decoder.decode(value, { stream: true });
      let boundary; while ((boundary = buffer.indexOf('\n\n')) >= 0) {
        const frame = buffer.slice(0, boundary); buffer = buffer.slice(boundary + 2); const event = frame.match(/^event: (.+)$/m)?.[1]; const dataLine = frame.split('\n').find(x => x.startsWith('data: ')); if (!dataLine) continue;
        let data; try { data = JSON.parse(dataLine.slice(6)); } catch { continue; }
        if (event === 'reply') { if (!replyNode) replyNode = addMessage('', 'assistant'); replyNode.textContent += data.text || ''; $('messages').scrollTop = $('messages').scrollHeight; }
        if (event === 'trace') { $('trace-items').innerHTML = ''; const row = document.createElement('div'); row.className = 'trace-row'; row.textContent = `✓ ${data.tool.replaceAll('_', ' ')}`; $('trace-items').append(row); if (data.tool === 'preview_order') renderPreview(data.result, Boolean(data.arguments?.acknowledge_over_limit)); }
        if (event === 'conversation') { conversationId = data.conversation_id; localStorage.setItem('twiggy_conversation', conversationId); }
        if (event === 'done') { $('trace').classList.add('hidden'); }
      }
    }
  } catch (error) { addMessage(error.message || 'Genie could not respond.', 'assistant'); $('trace').classList.add('hidden'); }
  if (replyNode?.textContent) {
    const match = replyNode.textContent.match(/Order\s*#(\d+)/i);
    if (/order placed/i.test(replyNode.textContent)) { $('preview-card').classList.add('hidden'); if (match) watchOrder(match[1]); }
    if (spokenReplies && 'speechSynthesis' in window) { const utterance = new SpeechSynthesisUtterance(replyNode.textContent); utterance.lang = $('voice-language').value; speechSynthesis.speak(utterance); }
  }
  await loadCart();
}

async function watchOrder(orderId) {
  $('order-status').classList.remove('hidden'); $('order-status').textContent = `Following order #${orderId}…`;
  try {
    const response = await fetch(`/api/orders/${orderId}/events`, { headers: authHeaders() }); const reader = response.body.getReader(), decoder = new TextDecoder(); let buffer = '';
    while (true) { const {value,done}=await reader.read(); if(done) break; buffer += decoder.decode(value,{stream:true}); let boundary; while((boundary=buffer.indexOf('\n\n'))>=0) { const frame=buffer.slice(0,boundary); buffer=buffer.slice(boundary+2); if(!frame.startsWith('event: status')) continue; const line=frame.split('\n').find(x=>x.startsWith('data: ')); if(!line) continue; const order=JSON.parse(line.slice(6)); $('order-status').textContent=`Order #${order.order_id} · ${order.status.replaceAll('_',' ')}`; } }
  } catch { $('order-status').textContent = `Order #${orderId} placed. Refresh tracking from your cart.`; }
}

$('chat-form').onsubmit = (e) => { e.preventDefault(); sendMessage($('message').value); };
$('preview-button').onclick = () => sendMessage('Please preview my current cart.');
$('confirm-button').onclick = () => sendMessage($('confirm-button').textContent.startsWith('Acknowledge') ? 'I acknowledge the over-budget amount.' : 'confirm');
$('close-preview').onclick = () => $('preview-card').classList.add('hidden');
$('refresh-cart').onclick = loadCart;
$('logout').onclick = logout;
$('edit-profile').onclick = async () => {
  if (!profile) return;
  const diet = prompt('Diet: veg, jain, eggetarian, or nonveg', profile.diet); if (!diet) return;
  const allergies = prompt('Allergies, comma separated', profile.allergens.join(', '));
  try { await jsonRequest('/api/profile', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...profile, diet, allergens: (allergies || '').split(',').map(x => x.trim()).filter(Boolean) }) }); await loadProfile(); }
  catch (e) { alert(e.message); }
};
document.querySelectorAll('.suggestion').forEach(button => button.onclick = () => sendMessage(button.textContent));
$('connect-toggle').onclick = () => { const panel=$('connect-panel'); panel.classList.toggle('hidden'); $('mcp-url').textContent=`${location.origin}/mcp`; };
$('show-token').onclick = () => { $('token-value').textContent=token; $('token-value').classList.toggle('hidden'); };
$('copy-connection').onclick = async () => { await navigator.clipboard.writeText(`MCP URL: ${location.origin}/mcp\nAuthorization: Bearer ${token}`); $('copy-connection').textContent='Copied'; };
$('speak-toggle').onclick = () => { spokenReplies=!spokenReplies; $('speak-toggle').textContent=spokenReplies?'🔊':'🔈'; $('speak-toggle').title=spokenReplies?'Turn spoken replies off':'Turn spoken replies on'; };

function logout() { token = ''; conversationId = ''; localStorage.removeItem('twiggy_token'); localStorage.removeItem('twiggy_conversation'); $('app').classList.add('hidden'); $('welcome').classList.remove('hidden'); }

if ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window) {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition; const recognition = new SpeechRecognition(); recognition.interimResults = false;
  $('mic').onclick = () => { recognition.lang=$('voice-language').value; recognition.start(); }; recognition.onresult = e => { $('message').value = e.results[0][0].transcript; $('message').focus(); };
} else $('mic').classList.add('hidden');
if (!('speechSynthesis' in window)) $('speak-toggle').classList.add('hidden');

if (token) showApp();
