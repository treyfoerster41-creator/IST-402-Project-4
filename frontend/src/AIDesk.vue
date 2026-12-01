<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue';
import { LiveVoice } from './liveVoice.js';
import AnswerText from './AnswerText.vue';
const props = defineProps({ symbol: String, settings: Object, captureChart: Function });
const info = ref(null), runs = ref([]), selected = ref(''), account = ref(null);
const error = ref(''), busy = ref(''), question = ref('Why did this account trade or stay flat?');
const chat = ref(null), vision = ref(null), capture = ref(null), voiceState = ref('off'), voiceError = ref('');
const transcripts = ref([]), voiceSnapshot = ref(null), sentContext = ref(null), decisionChoice = ref('');
let timer, disposed = false, selectionVersion = 0, polling = false;
const run = computed(() => account.value?.run);
const bot = computed(() => account.value?.bot);
const inspectedDecision = computed(() => account.value?.decisions.find(d=>d.id===decisionChoice.value) || account.value?.decisions[0]);
const parsedDecision = d => { try { return JSON.parse(d.response?.text || '{}'); } catch { return {action: 'invalid response'}; } };
const date = value => value ? new Date(value).toLocaleString() : '—';
const usd = value => Number(value || 0).toLocaleString('en-US', {style: 'currency', currency: 'USD'});
const voice = new LiveVoice(event => {
  if (event.type === 'ready') { voiceState.value = 'listening'; voiceSnapshot.value = event; }
  if (event.type === 'audio') voiceState.value = 'speaking';
  if (event.type === 'turn_complete' || event.type === 'interrupted') voiceState.value = 'listening';
  if (event.type === 'closed') voiceState.value = 'off';
  if (event.type === 'error') { voiceState.value = 'off'; voiceError.value = event.message; }
  if (event.type === 'transcript') {
    const last = transcripts.value.at(-1);
    if (last?.role === event.role) last.text = (last.text + event.text).slice(-8000);
    else transcripts.value.push({role: event.role, text: event.text});
    transcripts.value = transcripts.value.slice(-12);
  }
});
async function api(path, body) {
  const response = await fetch('/api/ai'+path, body === undefined ? undefined : {method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)});
  const data = await response.json();
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Check the account settings or chart capture and try again.');
  return data;
}
async function refresh() {
  if (polling || disposed) return;
  polling = true;
  const id = selected.value, version = selectionVersion;
  try {
    const [status, list, current] = await Promise.all([api('/status'), fetch('/api/trading/runs').then(r => {if (!r.ok) throw Error('Accounts unavailable'); return r.json();}), id ? api('/accounts/'+id) : null]);
    if (disposed || version !== selectionVersion) return;
    info.value = status; runs.value = list.runs; account.value = current;
    if (!id && list.runs.length) selected.value = list.runs[0].id;
  } catch { if (!disposed) error.value = 'AI workspace refresh failed. Check the backend connection.'; }
  finally { polling = false; }
}
async function act(label, fn) {
  if (busy.value) return;
  busy.value = label; error.value = '';
  const version = selectionVersion;
  try { await fn(version); }
  catch (e) { if (!disposed && version === selectionVersion) error.value = e.message; }
  finally { busy.value = ''; await refresh(); }
}
function newAccount() {
  act('Creating account', async () => {
    const data = await api('/accounts', {...props.settings, mode: 'paper', source: 'yahoo', symbol: props.symbol});
    selected.value = data.id;
  });
}
function review() { act('Asking Gemini', async version => { const d = await api('/decisions/'+selected.value, {}); if (version === selectionVersion) sentContext.value = d.context; }); }
function automate(action) { act(action === 'start' ? 'Starting bot' : 'Pausing bot', () => api('/accounts/'+selected.value+'/'+action, {})); }
function ask() { act('Asking Gemini', async version => { const result = await api('/chat/'+selected.value, {question: question.value}); if (version === selectionVersion) { chat.value = result; sentContext.value = result.context; } }); }
function inspect() {
  act('Interpreting chart', async version => {
    capture.value = props.captureChart();
    const result = await api('/vision/'+selected.value, {...capture.value, question: 'Explain the visible candle trend and SMA crossover. Compare it with the selected simulated account, mentioning any uncertainty or mismatch.'});
    if (version === selectionVersion) { vision.value = result; sentContext.value = result.context; }
  });
}
function startVoice() {
  voiceError.value = ''; transcripts.value = []; voiceSnapshot.value = null; voiceState.value = 'connecting'; voice.start(selected.value);
}
function stopVoice() { voice.stop(); voiceState.value = 'off'; }
watch(selected, async () => {
  selectionVersion++; decisionChoice.value = ''; account.value = null; chat.value = null; vision.value = null; capture.value = null; sentContext.value = null; stopVoice();
  await refresh();
});
onMounted(() => { refresh(); timer = setInterval(refresh, 2000); });
onBeforeUnmount(() => { disposed = true; clearInterval(timer); voice.stop(); });
</script>
<template>
<section class="ai-desk" aria-label="AI assisted trading">
  <div class="section-heading"><div><p class="eyebrow">ASSIGNMENT 4.3 / AI ASSISTANT</p><h2>A second look before the trade.</h2></div><span class="simulation-badge">SIMULATED ONLY</span></div>
  <p>The SMA crossover proposes a direction. Gemini reviews it. The account trades only after the backend checks the response.</p>
  <div class="ai-provider"><span class="status" :class="{good:info?.configured}">{{info?.configured?'Gemini configured':'Gemini not configured'}}</span><span>{{info?.model || 'Checking provider…'}} · Voice: {{info?.live_model || '—'}}</span></div>
  <p v-if="info && !info.configured" class="warning">Add GEMINI_API_KEY to the ignored project .env and restart the backend to use live AI. Saved simulations remain available.</p>
  <div class="ai-context-select"><label>Assistant context<select v-model="selected" aria-label="Assistant context" :disabled="!!busy"><option value="" disabled>Choose a saved account or backtest</option><option v-for="r in runs" :key="r.id" :value="r.id">{{r.symbol}} · {{r.mode}} · {{date(r.created_ms)}}</option></select></label><button @click="newAccount" :disabled="!!busy || !settings" class="primary">Create AI paper account</button></div>
  <p class="assumptions">New AI accounts use {{symbol}} and the strategy settings above: SMA {{settings?.fast}} / {{settings?.slow}}, {{settings?.quantity}} units, {{usd(settings?.cash)}} starting cash. Existing accounts keep their own settings.</p>
  <p v-if="error" role="alert" class="warning">{{error}}</p>
  <p v-if="busy" class="ai-progress" role="status">{{busy}}…</p>
  <template v-if="run">
    <div class="ai-account-header"><b>{{bot?'AI paper account':run.mode==='paper'?'SMA paper account':'Historical backtest'}} · {{run.symbol}}</b><span>{{bot?.enabled?'Automation running':bot?'Automation paused':'Read-only assistant context'}} · {{run.status}}</span></div>
    <div class="ai-stats" data-testid="ai-account-state"><div><small>Equity</small><strong>{{usd(run.totals.equity)}}</strong></div><div><small>Cash</small><strong>{{usd(run.totals.cash)}}</strong></div><div><small>Position</small><strong>{{Number(run.totals.position)}} units</strong></div><div><small>Realized P/L</small><strong>{{usd(run.totals.realized)}}</strong></div><div><small>Open P/L</small><strong>{{usd(run.totals.unrealized)}}</strong></div></div>
    <div v-if="bot" class="ai-bot-panel">
      <div class="buttons"><button @click="review" :disabled="!!busy || !info?.configured || run.status!=='running'">Review latest candle</button><button v-if="!bot.enabled" class="primary" @click="automate('start')" :disabled="!!busy || !info?.configured || run.status!=='running'">Start AI bot</button><button v-else @click="automate('pause')" :disabled="!!busy">Pause AI bot</button></div>
      <p>One decision per completed candle. {{bot.enabled?`${bot.remaining} model calls left · Ends ${date(bot.expires_ms)}`:'Start allows up to 10 calls over 10 minutes.'}} Manual review can also queue an eligible simulated order. Pause cancels pending AI orders; it keeps any filled position.</p>
      <label v-if="account.decisions.length" class="decision-picker">Decision to inspect<select v-model="decisionChoice" aria-label="Decision to inspect"><option value="">Latest decision (updates live)</option><option v-for="d in account.decisions" :key="d.id" :value="d.id">{{parsedDecision(d).action?.toUpperCase() || 'UNAVAILABLE'}} · {{d.order?.status || d.status}} · {{date(d.created_ms)}}</option></select></label>
      <div v-if="inspectedDecision" class="ai-decision" data-testid="ai-latest-decision">
        <div class="ai-decision-title"><b>{{parsedDecision(inspectedDecision).action?.toUpperCase() || inspectedDecision.status.toUpperCase()}}</b><span>{{inspectedDecision.order?.status || inspectedDecision.status}} · {{date(inspectedDecision.created_ms)}}</span></div>
        <p>{{parsedDecision(inspectedDecision).reason || 'No valid model decision was returned.'}}</p>
        <div class="decision-path"><span>SMA: {{inspectedDecision.context.candidate_action}}</span><span>Model: {{parsedDecision(inspectedDecision).action || 'unavailable'}}</span><span>Result: {{inspectedDecision.fill?'simulated fill':inspectedDecision.order?.status || inspectedDecision.status}}</span></div>
        <ul><li v-for="check in inspectedDecision.checks" :key="check">{{check}}</li></ul>
        <p v-if="inspectedDecision.fill">Filled {{inspectedDecision.fill.side}} {{inspectedDecision.fill.quantity}} at {{usd(inspectedDecision.fill.price)}} · Fee {{usd(inspectedDecision.fill.fee)}} · Cash after {{usd(inspectedDecision.fill.cash_after)}} · Receipt #{{inspectedDecision.fill.receipt_seq}}</p>
        <details><summary>Decision inputs and response</summary><p>{{inspectedDecision.response?.model || 'No completed provider response'}} · {{inspectedDecision.id}}</p><pre>{{JSON.stringify({context:inspectedDecision.context,response:inspectedDecision.response,account_after_check:inspectedDecision.after},null,2)}}</pre></details>
      </div>
      <p v-else class="ai-placeholder">Waiting for the first review. A fresh Yahoo quote and two warmed-up SMAs are required. No crossover means hold.</p>
      <details v-if="account.decisions.length > 1"><summary>Earlier decisions ({{account.decisions.length-1}})</summary><div v-for="d in account.decisions.slice(1)" :key="d.id" class="earlier-decision"><b>{{date(d.created_ms)}} · {{parsedDecision(d).action || 'unavailable'}} · {{d.order?.status || d.status}}</b><p>{{parsedDecision(d).reason || d.checks.join('; ')}}</p></div></details>
    </div>
    <details v-if="bot" class="decision-details"><summary>AI account orders & fills ({{run.orders.length}} orders)</summary><div class="table-scroll"><table aria-label="AI orders and fills"><thead><tr><th>Decision</th><th>Side</th><th>Status</th><th>Units</th><th>Fill price</th><th>Fee</th><th>Cash after</th></tr></thead><tbody><tr v-for="o in run.orders" :key="o.id"><td>{{date(o.decision_ms)}}</td><td>{{o.side}}</td><td>{{o.status}}</td><td>{{o.quantity}}</td><td>{{o.fill_id?usd(run.fills[o.fill_id-1].price):'—'}}</td><td>{{o.fill_id?usd(run.fills[o.fill_id-1].fee):'—'}}</td><td>{{o.fill_id?usd(run.fills[o.fill_id-1].cash_after):'—'}}</td></tr><tr v-if="!run.orders.length"><td colspan="7">No simulated orders yet.</td></tr></tbody></table></div></details>
    <div class="ai-interactions">
      <article class="assistant-card"><p class="eyebrow">TEXT / GROUNDED CHAT</p><h3>Ask about this account.</h3><p>Receives the latest account snapshot, recent orders, fills, and completed candles. It cannot place trades.</p><form @submit.prevent="ask"><label for="ai-question">Your question</label><textarea id="ai-question" v-model="question" rows="3" maxlength="1200" required></textarea><button class="primary" :disabled="!!busy || !info?.configured || !question.trim()">Ask Gemini</button></form><div v-if="chat" class="assistant-answer" data-testid="chat-answer"><small>{{chat.model}} · Snapshot {{date(chat.context.captured_ms)}}</small><AnswerText :text="chat.text" /></div></article>
      <article class="assistant-card"><p class="eyebrow">VISION / CHART INTERPRETATION</p><h3>Read the chart with me.</h3><p>Sends a PNG of the market chart above plus this account’s context. Chart symbol: {{symbol}}. Model descriptions can be uncertain.</p><button @click="inspect" :disabled="!!busy || !info?.configured">Capture & explain chart</button><img v-if="capture" :src="capture.image" alt="The market chart image sent to Gemini" class="chart-capture"><div v-if="vision" class="assistant-answer" data-testid="vision-answer"><small>{{vision.model}} · {{capture.mode}} chart</small><AnswerText :text="vision.text" /></div></article>
    </div>
    <article class="assistant-card voice-card"><div><p class="eyebrow">LIVE AUDIO / TWO-WAY CONVERSATION</p><h3>Talk it through.</h3><p>Speak to Gemini and hear its reply. Your microphone streams only while connected. The account snapshot stays fixed for this session; reconnect to refresh it. Two-minute limit.</p></div><div class="buttons"><button v-if="voiceState==='off'" @click="startVoice" :disabled="!info?.configured" class="primary">Connect voice</button><button v-else @click="stopVoice">End voice</button><span class="voice-state" role="status">{{voiceState}}</span></div><p v-if="voiceError" class="warning" role="alert">{{voiceError}}</p><p v-if="voiceSnapshot" class="assumptions">{{voiceSnapshot.model}} · {{voiceSnapshot.symbol}} · Snapshot {{date(voiceSnapshot.captured_ms)}}. Audio is not saved.</p><div class="voice-transcript" aria-live="polite"><p v-for="(line,i) in transcripts" :key="i"><b>{{line.role==='you'?'You':'Gemini'}}:</b> {{line.text}}</p></div></article>
    <details class="decision-details"><summary>What leaves this workstation?</summary><p>Decision and chat requests send a bounded snapshot of this selected simulation: symbol, recent sampled prices and timestamps, completed candles and SMAs, execution settings, cash, position, P/L, and recent orders and fills. Chat includes up to three prior exchanges. Vision also sends the chart PNG shown here. Voice sends microphone audio and a fixed account snapshot through the backend to Gemini. Text answers and decision evidence are saved locally; audio and images are not saved, only image hashes and audio session metadata. Provider data handling follows your Gemini account terms.</p><pre v-if="sentContext">{{JSON.stringify(sentContext,null,2)}}</pre></details>
  </template>
</section>
</template>
