import {test, expect} from '@playwright/test';

async function createAI(page) {
  await page.goto('/');
  const createdResponse=page.waitForResponse(r=>r.url().endsWith('/api/ai/accounts') && r.request().method()==='POST');
  await page.getByRole('button',{name:'Create AI paper account'}).click();
  const response=await createdResponse;
  expect(response.ok()).toBeTruthy();
  const created=await response.json();
  // The old account header can remain visible while the new account is loading.
  await expect(page.getByLabel('Assistant context')).toHaveValue(created.id);
  await expect(page.locator('.ai-account-header')).toContainText('AI paper account');
}

test('AI account is persistent, isolated from SMA trading, and reports missing provider', async ({page}) => {
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await createAI(page);
  await expect(page.getByRole('button',{name:'Start AI bot'})).toBeDisabled();
  await expect(page.locator('.ai-provider')).toContainText('Gemini not configured');
  const id=await page.getByLabel('Assistant context').inputValue();
  const result=await (await page.request.get('/api/ai/accounts/'+id)).json();
  expect(result.run.config.controller).toBe('ai');expect(result.run.orders).toEqual([]);
  await page.reload();
  await expect(page.getByLabel('Assistant context')).toHaveValue(id);
  await expect(page.getByTestId('ai-account-state')).toContainText('$10,000.00');
  expect(errors).toEqual([]);
});

test('real local API refuses unsafe decision and chat without a provider', async ({page}) => {
  await createAI(page);
  const id=await page.getByLabel('Assistant context').inputValue();
  const decision=await page.request.post('/api/ai/decisions/'+id,{data:{}});
  expect(decision.status()).toBe(409);expect((await decision.json()).detail).toContain('feed');
  const chat=await page.request.post('/api/ai/chat/'+id,{data:{question:'What is my position?'}});
  expect(chat.status()).toBe(503);
  const result=await (await page.request.get('/api/ai/accounts/'+id)).json();
  expect(result.run.orders).toEqual([]);
});

test('mocked chat displays context and unavailable-service error', async ({page}) => {
  await page.route('**/api/ai/status',r=>r.fulfill({json:{configured:true,model:'MOCK TEST',live_model:'MOCK TEST'}}));
  await createAI(page);
  await page.route('**/api/ai/chat/*',r=>r.fulfill({json:{text:'MOCK: Your simulated position is zero.',model:'MOCK TEST',context:{captured_ms:Date.now()}}}));
  await page.getByRole('button',{name:'Ask Gemini',exact:true}).click();
  await expect(page.getByTestId('chat-answer')).toContainText('MOCK: Your simulated position is zero');
  await page.unroute('**/api/ai/chat/*');
  await page.route('**/api/ai/chat/*',r=>r.fulfill({status:503,json:{detail:'MOCK: Gemini service unavailable'}}));
  await page.getByRole('button',{name:'Ask Gemini',exact:true}).click();
  await expect(page.getByRole('alert')).toContainText('MOCK: Gemini service unavailable');
});

test('microphone denial is visible and connecting state is cleared', async ({page}) => {
  await page.addInitScript(()=>{navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('Denied for test','NotAllowedError');};});
  await page.route('**/api/ai/status',r=>r.fulfill({json:{configured:true,model:'MOCK TEST',live_model:'MOCK TEST'}}));
  await createAI(page);
  await page.getByRole('button',{name:'Connect voice'}).click();
  await expect(page.getByRole('alert')).toContainText('Microphone permission was denied');
  await expect(page.getByRole('button',{name:'Connect voice'})).toBeEnabled();
  await expect(page.getByRole('button',{name:'End voice'})).toHaveCount(0);
});

test('actual chart PNG is passed to the mocked vision endpoint', async ({page}) => {
  await page.route('**/api/ai/status',r=>r.fulfill({json:{configured:true,model:'MOCK TEST',live_model:'MOCK TEST'}}));
  await page.route('**/api/observations/AAPL',r=>r.fulfill({json:{rows:[
    {seq:1,identity:'mock1',revision:1,symbol:'AAPL',source_ms:1800000000000,received_ms:1800000001000,price:100,day_volume:100},
    {seq:2,identity:'mock2',revision:1,symbol:'AAPL',source_ms:1800000060000,received_ms:1800000061000,price:102,day_volume:110}
  ]}}));
  let payload;
  await page.route('**/api/ai/vision/*',async r=>{payload=r.request().postDataJSON();await r.fulfill({json:{text:'MOCK chart interpretation',model:'MOCK TEST',context:{captured_ms:Date.now()}}});});
  await createAI(page);
  await page.getByRole('button',{name:'Recorded replay',exact:true}).click();
  await page.getByRole('button',{name:'Capture & explain chart'}).click();
  await expect(page.getByTestId('vision-answer')).toContainText('MOCK chart interpretation');
  expect(payload.image.startsWith('data:image/png;base64,')).toBeTruthy();
  expect(Buffer.from(payload.image.split(',')[1],'base64').length).toBeGreaterThan(1000);
  expect(payload.mode).toBe('replay');
  await expect(page.getByAltText('The market chart image sent to Gemini')).toBeVisible();
});

test('mocked live audio failure releases microphone tracks and allows reconnect', async ({page}) => {
  await page.addInitScript(()=>{
    navigator.mediaDevices.getUserMedia=async()=>{
      const context=new AudioContext(), output=context.createMediaStreamDestination();
      const tone=context.createOscillator();tone.connect(output);tone.start();
      window.testStream=output.stream;window.testAudioContext=context;
      return output.stream;
    };
  });
  await page.route('**/api/ai/status',r=>r.fulfill({json:{configured:true,model:'MOCK TEST',live_model:'MOCK TEST'}}));
  let gotPCM=false;
  await page.routeWebSocket('**/api/ai/audio/*',ws=>{
    ws.send(JSON.stringify({type:'ready',model:'MOCK',symbol:'AAPL',captured_ms:Date.now()}));
    ws.onMessage(raw=>{
      const message=JSON.parse(raw.toString());
      if(message.type==='audio') {
        gotPCM=Buffer.from(message.data,'base64').length===3200;
        ws.send(JSON.stringify({type:'error',message:'MOCK live provider disconnected'}));
      }
    });
  });
  await createAI(page);
  await page.getByRole('button',{name:'Connect voice'}).click();
  await expect(page.getByRole('alert')).toContainText('MOCK live provider disconnected');
  await expect(page.getByRole('button',{name:'Connect voice'})).toBeEnabled();
  expect(gotPCM).toBeTruthy();
  expect(await page.evaluate(()=>window.testStream.getTracks().every(t=>t.readyState==='ended'))).toBeTruthy();
  await page.evaluate(()=>window.testAudioContext.close());
});
