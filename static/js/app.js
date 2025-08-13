// Heartbeat for active session
async function startHeartbeat(sessionId){
  if(!sessionId) return;
  async function ping(){
    try{
      const res = await fetch('/api/heartbeat',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({session_id:sessionId})
      });
      const data = await res.json();
      if(!data.active){
        window.location.href='/disconnected';
        return;
      }
      if(data.remaining_seconds !== undefined){
        const el = document.querySelector('.countdown');
        if(el){ el.textContent = secondsToHMS(data.remaining_seconds); }
      }
    }catch(e){ console.error(e); }
  }
  setInterval(ping, 15000);
  ping();
}

function secondsToHMS(s){
  s = Math.max(0, Math.floor(s));
  const h = Math.floor(s/3600);
  const m = Math.floor((s%3600)/60);
  const sec = s%60;
  return `${h}h ${m}m ${sec}s`;
}
