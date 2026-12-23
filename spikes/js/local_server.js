// Result lands in globalThis.__probeLocal; pair with spikes/echo_server.py on 127.0.0.1:8765.
(() => {
  const r = (globalThis.__probeLocal = {});
  const xhr = (method, url, body, key) => {
    try {
      const x = new XMLHttpRequest();
      x.onload = () => { r[key] = 'load status=' + x.status + ' body=' + String(x.responseText).slice(0, 80); };
      x.onerror = () => { r[key] = 'error status=' + x.status; };
      x.open(method, url);
      if (body) x.setRequestHeader('Content-Type', 'application/json');
      x.send(body);
    } catch (e) { r[key] = 'threw ' + e; }
  };
  xhr('GET', 'http://127.0.0.1:8765/xhr-get', null, 'get');
  xhr('POST', 'http://127.0.0.1:8765/xhr-post', JSON.stringify({ hello: 'bridge' }), 'post');
  xhr('GET', 'http://localhost:8765/xhr-localhost', null, 'localhost');
  try {
    const ws = new WebSocket('ws://127.0.0.1:8765/ws');
    ws.onopen = () => { r.wsOpen = true; };
    ws.onmessage = (m) => { r.wsMessage = String(m.data); };
    ws.onerror = (e) => { r.wsError = String(e && e.message || e); };
    ws.onclose = (e) => { r.wsClose = e && e.code; };
  } catch (e) { r.ws = 'threw ' + e; }
  return 'started';
})()
