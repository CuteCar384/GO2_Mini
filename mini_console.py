#!/usr/bin/env python3
"""Small Foxy-native Go2 console: dual-stick drive, fixed WAV announcements and push-to-talk."""
import base64
import io
import json
import math
import os
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import rclpy
from rclpy.node import Node
from unitree_api.msg import Request

ROOT = Path(os.environ.get("GO2_MINI_HOME", Path.home() / "GO2_Mini"))
SOUNDS = ROOT / "sounds"
SOUNDS_EDGE = ROOT / "sounds_edge"
RECORDINGS = ROOT / "recordings"
RECORDINGS_LOCK = threading.RLock()
PORT = int(os.environ.get("GO2_MINI_PORT", "8000"))
MAX_AUDIO = 2 * 1024 * 1024
FIXED_PHRASES = (
    "您好，欢迎光临！请问您办理什么业务？",
    "办理养老金业务智慧柜员机就能办，不用排队，我带您过去。",
    "阿姨您慢点，请跟我到1号柜台办理。",
    "给您提个醒，记住‘三不一多’：未知链接不点击、陌生来电不轻信、个人信息不透露、转账汇款多核实。",
    "您的业务办好了吧？请带好随身物品，欢迎下次光临。您慢走，有问题随时来问我。",
)
ROBOT_ACTIONS = (("开心", 1020), ("打招呼", 1016), ("坐下", 1009), ("趴下", 1005),
                 ("前空翻", 1030), ("左空翻", 2041), ("后空翻", 2043))


def _existing_recording_ids():
    ids = []
    for path in RECORDINGS.glob("recording_*.wav"):
        try:
            number = int(path.stem.rsplit("_", 1)[1])
        except (IndexError, ValueError):
            continue
        if number > 0 and path.is_file():
            ids.append(number)
    return ids


def _recording_path(recording_id):
    if isinstance(recording_id, bool) or not isinstance(recording_id, int) or recording_id < 1:
        raise ValueError("invalid recording id")
    return RECORDINGS / ("recording_%d.wav" % recording_id)


def _validate_recording(data):
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() != 22050:
                raise ValueError("WAV must be mono 16-bit 22050 Hz")
            if wav.getnframes() < 1:
                raise ValueError("recording is empty")
    except (EOFError, OSError, wave.Error) as exc:
        raise ValueError("invalid WAV recording") from exc


def save_recording(data):
    _validate_recording(data)
    with RECORDINGS_LOCK:
        RECORDINGS.mkdir(parents=True, exist_ok=True)
        counter = RECORDINGS / ".next_recording_id"
        number = max(_existing_recording_ids(), default=0) + 1
        try:
            number = max(number, int(counter.read_text(encoding="ascii").strip()))
        except (OSError, ValueError):
            pass
        path = _recording_path(number)
        temp = RECORDINGS / (".%s.%d.%d.tmp" % (path.name, os.getpid(), threading.get_ident()))
        counter_temp = RECORDINGS / (".next_recording_id.%d.%d.tmp" % (os.getpid(), threading.get_ident()))
        try:
            with temp.open("xb") as output:
                output.write(data)
            temp.chmod(0o600)
            os.replace(str(temp), str(path))
            counter_temp.write_text("%d\n" % (number + 1), encoding="ascii")
            os.replace(str(counter_temp), str(counter))
        finally:
            temp.unlink(missing_ok=True)
            counter_temp.unlink(missing_ok=True)
        return number


def delete_recording(recording_id):
    path = _recording_path(recording_id)
    with RECORDINGS_LOCK:
        try:
            path.unlink()
        except FileNotFoundError as exc:
            raise ValueError("recording not found") from exc


def sound_items():
    items = [{"id": str(index + 1), "label": text} for index, text in enumerate(FIXED_PHRASES)]
    with RECORDINGS_LOCK:
        for number in sorted(_existing_recording_ids()):
            items.append({"id": "recording-%d" % number, "label": "录音%d" % number,
                          "recording_id": number})
    return items

PAGE = r'''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no"><title>Go2 Mini</title>
<style>
:root{color-scheme:light;--ink:#3c332c;--muted:#887c70;--paper:#f3eee7;--card:#fffaf4;--line:#e6d9ca;--clay:#c66d4e;--shadow:0 5px 14px #63432a18,0 1px 2px #63432a18}
*{box-sizing:border-box}body{font:15px/1.45 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:radial-gradient(ellipse at top,#fff9f1 0,#f3eee7 65%);color:var(--ink);margin:0;padding:18px;max-width:760px;margin-inline:auto}header{display:flex;align-items:center;justify-content:space-between;margin:0 2px 16px}h1{font-size:20px;letter-spacing:-.03em;margin:0}header small{color:var(--muted)}.badge{font-size:11px;color:#55644b;background:#e8eddf;padding:5px 9px;border-radius:99px;border:1px solid #d8dfcb}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:15px;margin:12px 0;box-shadow:var(--shadow)}.sticks{display:grid;grid-template-columns:1fr 1fr;gap:14px}.stick-wrap{text-align:center;color:var(--muted);font-size:12px}.stick{width:min(35vw,210px);height:min(35vw,210px);margin:auto;border:1px solid #d8cabc;border-radius:50%;position:relative;touch-action:none;background:radial-gradient(circle at 50% 42%,#f8f2eb,#e9dfd3);box-shadow:inset 0 4px 12px #69523a20,inset 0 -2px 4px #fff}.knob{position:absolute;width:35%;height:35%;left:32.5%;top:32.5%;border-radius:50%;background:linear-gradient(150deg,#fff,#e4d8ca);border:1px solid #d2c2b1;box-shadow:0 4px 9px #55412f35,inset 0 1px 2px #fff;transition:transform .08s ease-out}.controls{display:flex;gap:9px;margin-top:14px}button{font-size:14px;font-weight:600;color:#fffaf5;background:linear-gradient(#cf795a,#b85e41);border:1px solid #a85237;border-radius:12px;padding:11px 15px;min-height:44px;box-shadow:0 3px 0 #93482f,0 5px 10px #653a2620;touch-action:none;transition:transform .08s,filter .12s,box-shadow .08s}button:active,.pressed{transform:translateY(2px);filter:brightness(.94);box-shadow:0 1px 0 #93482f,0 2px 5px #653a2620}.stop{background:linear-gradient(#8f5549,#784137);border-color:#6f392f;box-shadow:0 3px 0 #63332b,0 5px 10px #653a2620}#talk{flex:1}.sound-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}h2{font-size:15px;margin:0}input[type=file]{display:block;width:100%;font-size:12px;color:var(--muted);padding:8px;border:1px dashed var(--line);border-radius:10px;background:#fcf7f0}.sounds{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.sound-item{display:flex;align-items:center;gap:7px;flex:1 1 100%;min-width:0}.sound-item>.sound-play{flex:1;min-width:0}.sounds button{background:linear-gradient(#879276,#6f7c61);border-color:#606d52;box-shadow:0 3px 0 #536047,0 5px 10px #653a2618}.sounds button.recording-delete{background:linear-gradient(#c88770,#a96c58);border-color:#945743;box-shadow:0 3px 0 #7e4939,0 5px 10px #653a2618}.sounds button.flip-action{background:linear-gradient(#df6659,#b83231);border-color:#a52828;box-shadow:0 3px 0 #8c2222,0 5px 10px #8c222225}.volume-control{display:flex;align-items:center;gap:10px;margin-top:12px}.volume-control button{width:44px;min-width:44px;padding:8px;font-size:20px}.volume-control input{flex:1}label{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--muted)}input[type=range]{accent-color:var(--clay);flex:1}small{color:var(--muted)}.voice-row{display:flex;align-items:center;gap:10px;margin:10px 0 2px}.voice-toggle{position:relative;display:flex;align-items:center;gap:0;width:132px;min-height:38px;padding:3px;background:#e8ded3;border:1px solid var(--line);border-radius:999px;box-shadow:inset 0 2px 5px #63432a18;color:var(--ink)}.voice-toggle span{z-index:1;flex:1;text-align:center;font-size:12px;color:var(--muted);transition:color .2s}.voice-toggle span.active{color:#fffaf5}.voice-toggle i{position:absolute;left:3px;top:3px;width:calc(50% - 3px);height:calc(100% - 6px);border-radius:999px;background:linear-gradient(#cf795a,#b85e41);box-shadow:0 2px 4px #653a2640;transition:transform .2s}.voice-toggle[data-voice="2"] i{transform:translateX(100%)}#hint{min-height:18px;margin:8px 2px 0;color:#758269;font-size:12px}
@media (orientation:landscape) and (max-height:600px){body{max-width:none;padding:8px}.card{padding:10px;margin:8px 0}.stick{width:min(40vh,250px);height:min(40vh,250px)}.sticks{gap:24px}}
.forced-landscape body{position:fixed;top:0;left:100vw;width:100vh;height:100vw;max-width:none;overflow:auto;padding:8px;transform:rotate(90deg);transform-origin:top left}.forced-landscape .card,.landscape-layout .card{padding:10px;margin:8px 0}.forced-landscape .stick,.landscape-layout .stick{width:min(40vh,250px);height:min(40vh,250px)}.forced-landscape .sticks,.landscape-layout .sticks{gap:24px}
.forced-portrait body{position:relative;top:auto;left:auto;width:min(100%,520px);height:auto;max-width:520px;min-height:100vh;overflow:auto;padding:18px;transform:none;transform-origin:initial;margin-inline:auto}
</style>
<header><div><h1>GO2 · MINI</h1><small>遥控与语音</small></div><div><button id=rotate>横屏</button> <span class=badge>● FOXY</span></div></header>
<section class="card"><div class=sticks><div class=stick-wrap><div class=stick id=L><i class=knob></i></div><p>左杆 · 前进 / 横移</p></div><div class=stick-wrap><div class=stick id=R><i class=knob></i></div><p>右杆 · 左右转向</p></div></div><label>速度 <input id=s type=range min=.4 max=1.6 step=.2 value=.8><span id=sv>.8</span> m/s</label><div class=controls><button class=stop id=stop>停止</button><button id=talk>按住录音播报</button></div><div id=hint aria-live=polite></div></section>
<section class=card><div class=sound-head><h2>动作</h2><small>翻转动作请确认周边安全</small></div><div class=sounds id=actions></div></section>
<section class=card><div class=sound-head><h2>固定播报</h2><small>固定文案不可删 · 录音可单条删除</small></div><div class=voice-row><small>切换音色</small><button id=voice-toggle class=voice-toggle type=button role=switch aria-checked=true data-voice=1><span>音色1</span><span>音色2</span><i></i></button></div><div class=sounds id=sounds></div><div class=volume-control><button id=vol-down aria-label=降低音量>−</button><input id=volume type=range min=0 max=10 step=1 value=10 aria-label=播报音量><button id=vol-up aria-label=提高音量>＋</button><small id=volume-label>100%</small></div></section>
<script>
const req=(p,b)=>fetch('/api/'+p,b===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});
async function postJson(path,body){const response=await req(path,body),result=await response.json();if(!response.ok||!result.ok)throw new Error(result.error||('HTTP '+response.status));return result;}
let axes={vx:0,vy:0,wz:0},active=false,timer=0;const dead=v=>Math.abs(v)<.12?0:Math.sign(v)*(Math.abs(v)-.12)/.88;
const hint=document.getElementById('hint');function sayHint(t){hint.textContent=t;setTimeout(()=>{if(hint.textContent===t)hint.textContent=''},2200)}function send(){req('joy',axes).catch(()=>sayHint('控制连接断开'))}function end(){active=false;clearInterval(timer);axes={vx:0,vy:0,wz:0};send()}
function bind(id,side){const el=document.getElementById(id),k=el.firstElementChild;let pid=null;function move(e){const r=el.getBoundingClientRect();let px=(e.clientX-r.left)/r.width,py=(e.clientY-r.top)/r.height;if(document.documentElement.classList.contains('forced-landscape'))[px,py]=[py,1-px];const x=Math.max(-1,Math.min(1,(px-.5)/.38)),y=Math.max(-1,Math.min(1,(py-.5)/.38));k.style.transform=`translate(${x*70}px,${y*70}px)`;if(side==='L'){const s=+document.getElementById('s').value;axes.vx=Math.max(-.6,Math.min(1.6,-dead(y)*s));axes.vy=Math.max(-.6,Math.min(.6,-dead(x)*.6))}else axes.wz=-dead(x)*1.4;if(!active){active=true;send();timer=setInterval(send,100)}}el.onpointerdown=e=>{e.preventDefault();pid=e.pointerId;el.setPointerCapture(pid);move(e)};el.onpointermove=e=>{if(e.pointerId===pid)move(e)};el.onpointerup=el.onpointercancel=()=>{pid=null;end();k.style.transform=''}}bind('L','L');bind('R','R');document.getElementById('s').oninput=e=>document.getElementById('sv').textContent=e.target.value;document.getElementById('stop').onclick=()=>{end();sayHint('已停止')};window.onblur=end;document.onvisibilitychange=()=>{if(document.hidden)end()};
async function refreshSounds(){const response=await req('sounds');if(!response.ok)throw new Error('列表加载失败');const data=await response.json(),box=document.getElementById('sounds');box.replaceChildren();for(const sound of data.sounds||[]){const play=document.createElement('button');play.className='sound-play';play.textContent=sound.label;play.onclick=async()=>{play.classList.add('pressed');try{await postJson('sound',{id:sound.id,voice:currentVoice});sayHint('正在播报：'+sound.label)}catch(error){sayHint('播报失败：'+error.message)}finally{setTimeout(()=>play.classList.remove('pressed'),350)}};if(sound.recording_id){const row=document.createElement('div');row.className='sound-item';row.append(play);const remove=document.createElement('button');remove.type='button';remove.className='recording-delete';remove.textContent='删除';remove.setAttribute('aria-label','删除'+sound.label);remove.onclick=async()=>{if(!confirm('确认删除'+sound.label+'？删除后无法恢复。'))return;try{await postJson('delete-recording',{recording_id:sound.recording_id});await refreshSounds();sayHint('已删除'+sound.label)}catch(error){sayHint('删除失败：'+error.message)}};row.append(remove);box.append(row)}else{box.append(play)}}}
refreshSounds().catch(error=>sayHint(error.message));
const voiceToggle=document.getElementById('voice-toggle'),voiceLabels=voiceToggle.querySelectorAll('span');let currentVoice=1;
function setVoice(voice,announce=true){currentVoice=voice===2?2:1;voiceToggle.dataset.voice=String(currentVoice);voiceToggle.setAttribute('aria-checked',currentVoice===2?'true':'false');voiceLabels.forEach((label,index)=>label.classList.toggle('active',index+1===currentVoice));localStorage.setItem('go2-mini-voice-v1',String(currentVoice));if(announce)sayHint('已切换到音色'+currentVoice)}
setVoice(localStorage.getItem('go2-mini-voice-v1')==='2'?2:1,false);voiceToggle.onclick=()=>setVoice(currentVoice===1?2:1);
req('actions').then(r=>r.json()).then(d=>{for(const a of d.actions||[]){const b=document.createElement('button');b.textContent=a.label;if(a.confirm)b.classList.add('flip-action');b.onclick=async()=>{if(a.confirm&&(!confirm('确认执行'+a.label+'？请确保机器人周围有足够空间。')||!confirm('二次确认：机器人将立即执行'+a.label+'。请确认周围无人和障碍物。')))return;end();b.classList.add('pressed');await req('action',{id:a.id});sayHint('已发送动作：'+a.label);setTimeout(()=>b.classList.remove('pressed'),400)};document.getElementById('actions').append(b)}});
const volume=document.getElementById('volume'),volumeLabel=document.getElementById('volume-label');let volumeTimer=0;function setVolume(level,send=true){level=Math.max(0,Math.min(10,Math.round(level)));volume.value=level;volumeLabel.textContent=(level*10)+'%';localStorage.setItem('go2-mini-volume-v2',String(level));if(send){clearTimeout(volumeTimer);volumeTimer=setTimeout(()=>req('volume',{level}).then(r=>{if(!r.ok)sayHint('音量设置失败')}).catch(()=>sayHint('音量控制连接断开')),160)}}const storedVolume=Number(localStorage.getItem('go2-mini-volume-v2'));setVolume(Number.isInteger(storedVolume)&&storedVolume>=0&&storedVolume<=10?storedVolume:10);volume.oninput=()=>setVolume(+volume.value);document.getElementById('vol-down').onclick=()=>setVolume(+volume.value-1);document.getElementById('vol-up').onclick=()=>setVolume(+volume.value+1);
let landscapeActive=false;const rotateBtn=document.getElementById('rotate'),root=document.documentElement,isLandscape=()=>matchMedia('(orientation: landscape)').matches;async function exitLandscape(){try{if(document.fullscreenElement&&screen.orientation?.lock)await screen.orientation.lock('portrait')}catch(e){}if(document.fullscreenElement)await document.exitFullscreen().catch(()=>{});try{screen.orientation?.unlock?.()}catch(e){}root.classList.remove('forced-landscape','landscape-layout');if(isLandscape())root.classList.add('forced-portrait');landscapeActive=false;rotateBtn.textContent='横屏';sayHint('已退出横屏')}rotateBtn.onclick=async()=>{if(landscapeActive){await exitLandscape();return}root.classList.remove('forced-portrait');try{if(root.requestFullscreen)await root.requestFullscreen();if(screen.orientation?.lock)await screen.orientation.lock('landscape');else throw new Error('unsupported');landscapeActive=true;rotateBtn.textContent='退出横屏';sayHint('已切换横屏')}catch(e){if(document.fullscreenElement)await document.exitFullscreen().catch(()=>{});if(isLandscape())root.classList.add('landscape-layout');else root.classList.add('forced-landscape');landscapeActive=true;rotateBtn.textContent='退出横屏';sayHint('横屏已切换：双杆在上，其他控制顺排')}};document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement&&landscapeActive){try{screen.orientation?.unlock?.()}catch(e){}root.classList.remove('forced-landscape','landscape-layout');if(isLandscape())root.classList.add('forced-portrait');landscapeActive=false;rotateBtn.textContent='横屏'}});window.addEventListener('orientationchange',()=>{if(!isLandscape()&&root.classList.contains('forced-portrait')){root.classList.remove('forced-portrait');rotateBtn.textContent='横屏'}else if(!isLandscape()&&landscapeActive&&!document.fullscreenElement){root.classList.remove('forced-landscape','landscape-layout');landscapeActive=false;rotateBtn.textContent='横屏'}});
let rec=null,stream=null,chunks=[];const talk=document.getElementById('talk');async function start(){if(rec)return;if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia){const origin=location.origin,msg=`浏览器因安全规则未开放麦克风（${origin} 是 HTTP 局域网地址）。电脑可用 SSH 隧道：ssh -L ${location.port}:127.0.0.1:${location.port} unitree@${location.hostname}，然后打开 http://localhost:${location.port}/。Chrome 也可在 chrome://flags/#unsafely-treat-insecure-origin-as-secure 中添加 ${origin} 并启用后重启。`;sayHint('麦克风需要 HTTPS 或 localhost');alert(msg);return}try{stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});rec=new MediaRecorder(stream);chunks=[];rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};rec.onstop=async()=>{
  stream.getTracks().forEach(t=>t.stop());
  const context=new AudioContext();
  try{
    const buf=await context.decodeAudioData(await new Blob(chunks).arrayBuffer()),src=buf.getChannelData(0),rate=22050,n=Math.floor(src.length*rate/buf.sampleRate),pcm=new Int16Array(n),gain=Math.min(4,.9/(Math.max(.01,...src.filter((_,i)=>i%64===0).map(Math.abs))));
    for(let i=0;i<n;i++){const x=i*buf.sampleRate/rate,j=Math.floor(x),f=x-j;pcm[i]=Math.max(-32768,Math.min(32767,((src[j]||0)*(1-f)+(src[j+1]||0)*f)*gain*32767))}
    const ab=new ArrayBuffer(44+pcm.byteLength),view=new DataView(ab),write=(offset,value)=>[...value].forEach((char,index)=>view.setUint8(offset+index,char.charCodeAt(0)));
    write(0,'RIFF');view.setUint32(4,36+pcm.byteLength,true);write(8,'WAVE');write(12,'fmt ');view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,1,true);view.setUint32(24,rate,true);view.setUint32(28,rate*2,true);view.setUint16(32,2,true);view.setUint16(34,16,true);write(36,'data');view.setUint32(40,pcm.byteLength,true);new Int16Array(ab,44).set(pcm);
    const bytes=new Uint8Array(ab);let binary='';for(let i=0;i<bytes.length;i+=0x8000)binary+=String.fromCharCode(...bytes.subarray(i,i+0x8000));
    const saved=await postJson('talk',{wav:btoa(binary)});
    await refreshSounds();sayHint('已保存并播报：'+saved.recording.label);
  }catch(error){sayHint('录音保存或播报失败');alert('录音保存或播报失败：'+String(error))}
  finally{await context.close().catch(()=>{});rec=null;talk.textContent='按住录音播报'}
};rec.start();talk.textContent='松开保存并播报';setTimeout(()=>{if(rec&&rec.state==='recording')rec.stop()},30000)}catch(e){alert('麦克风权限被拒绝或设备不可用：'+String(e))}}function stop(){if(rec&&rec.state==='recording')rec.stop()}talk.onpointerdown=e=>{e.preventDefault();start()};talk.onpointerup=talk.onpointercancel=talk.onpointerleave=stop;
</script>'''


class Mini(Node):
    def __init__(self):
        super().__init__('go2_mini_foxy')
        self.sport = self.create_publisher(Request, '/api/sport/request', 10)
        self.audio = self.create_publisher(Request, '/api/audiohub/request', 10)
        self.vui = self.create_publisher(Request, '/api/vui/request', 10)
        self.last_joy = 0.0
        self.lock = threading.Lock()
        self.audio_lock = threading.Lock()
        self.seq_lock = threading.Lock()
        self.seq = int(time.time() * 1000) % 1000000000
        self.create_timer(.1, self.watchdog)

    def request(self, pub, api, parameter=''):
        msg = Request()
        with self.seq_lock:
            self.seq = (self.seq + 1) % 1000000000
            msg.header.identity.id = self.seq
        msg.header.identity.api_id = int(api)
        msg.parameter = parameter
        pub.publish(msg)

    def move(self, vx, vy, wz):
        self.request(self.sport, 1008, json.dumps({'x': vx, 'y': vy, 'z': wz}))
        self.last_joy = time.monotonic()

    def action(self, action_id):
        self.request(self.sport, 1003)
        self.last_joy = 0.0
        if action_id == 'stand':
            self.request(self.sport, 1004)
            time.sleep(2.0)
            self.request(self.sport, 1002)
            return
        api_id = next((api for _, api in ROBOT_ACTIONS if str(api) == action_id), None)
        if api_id is None:
            raise ValueError('unknown action')
        self.request(self.sport, api_id)

    def set_volume(self, level):
        self.request(self.vui, 1003, json.dumps({'volume': level}))

    def watchdog(self):
        with self.lock:
            if self.last_joy and time.monotonic() - self.last_joy > .35:
                self.request(self.sport, 1003)
                self.last_joy = 0.0

    def play(self, data):
        with self.audio_lock:
            self._play(data)

    def _play(self, data):
        with wave.open(io.BytesIO(data), 'rb') as wav:
            if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() != 22050:
                raise ValueError('WAV must be mono 16-bit 22050 Hz')
            duration = wav.getnframes() / wav.getframerate()
        encoded = base64.b64encode(data).decode('ascii')
        blocks = [encoded[i:i+16384] for i in range(0, len(encoded), 16384)]
        self.request(self.audio, 4001)
        try:
            time.sleep(.15)
            for i, block in enumerate(blocks, 1):
                self.request(self.audio, 4003, json.dumps({'current_block_index': i, 'total_block_number': len(blocks), 'block_content': block}))
                time.sleep(.1)
            time.sleep(duration + .25)
        finally:
            self.request(self.audio, 4002)


def main():
    ROOT.mkdir(parents=True, exist_ok=True); SOUNDS.mkdir(parents=True, exist_ok=True)
    rclpy.init(); node = Mini()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def answer(self, data, typ='application/json'):
            raw = data.encode() if isinstance(data, str) else json.dumps(data, ensure_ascii=False).encode()
            self.send_response(200); self.send_header('Content-Type', typ+'; charset=utf-8'); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
        def do_GET(self):
            if self.path.startswith('/') and self.path.split('?',1)[0] == '/': return self.answer(PAGE, 'text/html')
            if self.path.startswith('/api/sounds'):
                return self.answer({'sounds':sound_items()})
            if self.path.startswith('/api/actions'):
                return self.answer({'actions':[{'id':str(api),'label':label,'confirm':api in (1030,2041,2043)} for label,api in ROBOT_ACTIONS] + [{'id':'stand','label':'站立 · 平衡站立','confirm':False}]})
            self.send_error(404)
        def do_POST(self):
            size=int(self.headers.get('Content-Length','0'))
            if size>MAX_AUDIO+100000: return self.send_error(413)
            try:
                d=json.loads(self.rfile.read(size) or b'{}')
                if self.path.startswith('/api/joy'):
                    vals=[float(d.get(k,0)) for k in ('vx','vy','wz')]
                    if any(not math.isfinite(v) for v in vals): raise ValueError('bad joystick values')
                    with node.lock: node.move(max(-.6,min(1.6,vals[0])),max(-.6,min(.6,vals[1])),max(-1.4,min(1.4,vals[2])))
                elif self.path.startswith('/api/sound'):
                    sound_id=str(d.get('id',''))
                    if sound_id.startswith('recording-'):
                        number_text=sound_id[len('recording-'):]
                        if not number_text.isdigit(): raise ValueError('invalid recording id')
                        p=_recording_path(int(number_text))
                    else:
                        voice=d.get('voice',1)
                        if isinstance(voice, bool) or not isinstance(voice, int) or voice not in (1,2):
                            raise ValueError('voice must be 1 or 2')
                        index=int(sound_id)-1
                        if not 0<=index<len(FIXED_PHRASES): raise ValueError('invalid phrase id')
                        bank=SOUNDS if voice==1 else SOUNDS_EDGE
                        p=bank/('phrase_%d.wav' % (index+1))
                    if not p.is_file(): raise ValueError('speech file missing: %s' % p.name)
                    threading.Thread(target=node.play,args=(p.read_bytes(),),daemon=True).start()
                elif self.path.startswith('/api/action'):
                    action_id=str(d.get('id',''))
                    valid={str(api) for _,api in ROBOT_ACTIONS}|{'stand'}
                    if action_id not in valid: raise ValueError('unknown action')
                    threading.Thread(target=node.action,args=(action_id,),daemon=True).start()
                elif self.path.startswith('/api/volume'):
                    raw_level=d.get('level')
                    if isinstance(raw_level, bool) or not isinstance(raw_level, int) or not 0<=raw_level<=10:
                        raise ValueError('volume must be an integer from 0 to 10')
                    node.set_volume(raw_level)
                elif self.path.startswith('/api/delete-recording'):
                    recording_id=d.get('recording_id')
                    if isinstance(recording_id, bool) or not isinstance(recording_id, int):
                        raise ValueError('invalid recording id')
                    delete_recording(recording_id)
                elif self.path.startswith('/api/talk'):
                    raw=base64.b64decode(d['wav'],validate=True)
                    if len(raw)>MAX_AUDIO: raise ValueError('recording too long')
                    recording_id=save_recording(raw)
                    threading.Thread(target=node.play,args=(raw,),daemon=True).start()
                    return self.answer({'ok':True,'recording':{'id':'recording-%d' % recording_id,
                                                                 'label':'录音%d' % recording_id}})
                else: return self.send_error(404)
                self.answer({'ok':True})
            except Exception as e: self.answer({'ok':False,'error':str(e)})
    server=ThreadingHTTPServer(('0.0.0.0',PORT),Handler); threading.Thread(target=server.serve_forever,daemon=True).start()
    print('Go2 Mini Foxy: http://0.0.0.0:%d/' % PORT,flush=True)
    try: rclpy.spin(node)
    finally: node.request(node.sport,1003); server.shutdown(); node.destroy_node(); rclpy.shutdown()

if __name__ == '__main__': main()
