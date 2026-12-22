import ctypes, io, json, time
from PIL import Image, ImageGrab
from i18n import get_lang, t

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()

VK_MAP = {
    "ESC": 0x1B, "ENTER": 0x0D, "SPACE": 0x20, "TAB": 0x09, "BACK": 0x08,
    "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27,
    "W": 0x57, "A": 0x41, "S": 0x53, "D": 0x44, "E": 0x45, "F": 0x46, "R": 0x52,
}

_SCREEN_TEMPLATE = """<!doctype html><html lang="__LANG__"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>__SCREEN_TITLE__</title><style>
*{box-sizing:border-box;margin:0;padding:0;-webkit-user-select:none;user-select:none}
body{background:#0d1117;color:#e6edf3;font-family:system-ui;display:flex;flex-direction:column;height:100dvh;overflow:hidden}
.top{display:flex;justify-content:space-between;align-items:center;gap:5px;padding:8px 10px;background:#161b22;border-bottom:1px solid #30363d;z-index:10}
.top a,.btn{background:#21262d;color:#e6edf3;border:1px solid #30363d;padding:6px 9px;border-radius:8px;text-decoration:none;font-size:13px;cursor:pointer;font-weight:600}
.btn:active,.btn.on{background:#238636;border-color:#2ea043}
.zoom-grp{display:flex;align-items:center;gap:4px}
.view{flex:1;display:flex;align-items:center;justify-content:center;overflow:hidden;background:#000;position:relative;touch-action:none}
#scr{max-width:100%;max-height:100%;object-fit:contain;transform-origin:center center;will-change:transform;pointer-events:none}
.dot{position:fixed;width:18px;height:18px;border:2px solid #2ea043;background:rgba(46,160,67,.35);border-radius:50%;transform:translate(-50%,-50%);pointer-events:none;z-index:20;animation:pop .35s ease-out forwards}
@keyframes pop{to{transform:translate(-50%,-50%) scale(1.8);opacity:0}}
.pad{background:#161b22;border-top:1px solid #30363d;padding:8px;display:flex;flex-direction:column;gap:6px;z-index:10}
.row{display:flex;gap:6px;justify-content:center;flex-wrap:wrap}
input{flex:1;background:#0d1117;border:1px solid #30363d;color:#fff;padding:8px;border-radius:8px;font-size:14px;-webkit-user-select:text;user-select:text}
</style></head><body>
<div class="top">
  <a href="/panel">←</a>
  <div class="zoom-grp">
    <button class="btn" onclick="stepZoom(-0.5)">🔍−</button>
    <button class="btn" id="zlbl" onclick="resetZoom()">1.0x</button>
    <button class="btn" onclick="stepZoom(0.5)">🔍+</button>
  </div>
  <div class="zoom-grp">
    <button class="btn on" id="hdBtn" onclick="toggleHd()">HD</button>
    <button class="btn" id="rmb" onclick="toggleRmb()">__LMB_BTN__</button>
  </div>
</div>
<div class="view" id="view"><img id="scr" src="/api/shot?hd=1" alt="screen"></div>
<div class="pad">
  <div class="row">
    <button class="btn" onclick="act({type:'dbl'})">2x</button>
    <button class="btn" onclick="act({type:'key',k:'W'})">W</button>
    <button class="btn" onclick="act({type:'key',k:'A'})">A</button>
    <button class="btn" onclick="act({type:'key',k:'S'})">S</button>
    <button class="btn" onclick="act({type:'key',k:'D'})">D</button>
    <button class="btn" onclick="act({type:'key',k:'SPACE'})">Space</button>
    <button class="btn" onclick="act({type:'key',k:'ENTER'})">Enter</button>
    <button class="btn" onclick="act({type:'key',k:'ESC'})">Esc</button>
  </div>
  <div class="row">
    <input id="txt" placeholder="__INPUT_PH__" onkeydown="if(event.key==='Enter')sendTxt()">
    <button class="btn" onclick="sendTxt()">__SEND_BTN__</button>
  </div>
</div>
<script>
const SCR_I18N = {lmb: __JS_LMB__, rmb: __JS_RMB__, eco: __JS_ECO__};
let rightMode=false, hdMode=true, scale=1, tx=0, ty=0;
const DEV = new URLSearchParams(location.search).get('dev') || (document.cookie.match(/dev_id=([^;]+)/)?.[1] || '');
const img=document.getElementById('scr'), view=document.getElementById('view'), zlbl=document.getElementById('zlbl');
if (DEV) {
  img.src = `/api/shot?hd=1&dev=${encodeURIComponent(DEV)}`;
  const backLink = document.querySelector('.top a');
  if (backLink) backLink.href = `/panel?dev=${encodeURIComponent(DEV)}`;
}

function applyTransform(){
  if(scale<=1){scale=1;tx=0;ty=0;}
  img.style.transform=`translate(${tx}px, ${ty}px) scale(${scale})`;
  zlbl.textContent=scale.toFixed(1)+'x';
}
function stepZoom(d){scale=Math.max(1,Math.min(5,scale+d));applyTransform();}
function resetZoom(){scale=1;tx=0;ty=0;applyTransform();}
function toggleRmb(){rightMode=!rightMode;const b=document.getElementById('rmb');b.textContent=rightMode?SCR_I18N.rmb:SCR_I18N.lmb;b.classList.toggle('on',rightMode);}
function toggleHd(){hdMode=!hdMode;const b=document.getElementById('hdBtn');b.textContent=hdMode?'HD':SCR_I18N.eco;b.classList.toggle('on',hdMode);}

function nextFrame(){
  const n=new Image();
  n.onload=()=>{img.src=n.src;setTimeout(nextFrame,220)};
  n.onerror=()=>setTimeout(nextFrame,1000);
  n.src=`/api/shot?hd=${hdMode?1:0}&dev=${encodeURIComponent(DEV)}&t=${Date.now()}`;
}
setTimeout(nextFrame,250);

function showDot(x,y){
  const d=document.createElement('div');d.className='dot';d.style.left=x+'px';d.style.top=y+'px';
  document.body.appendChild(d);setTimeout(()=>d.remove(),360);
}

function sendTap(cx,cy){
  const r=img.getBoundingClientRect();
  if(cx<r.left||cx>r.right||cy<r.top||cy>r.bottom)return;
  showDot(cx,cy);
  act({type:rightMode?'rclick':'click',x:(cx-r.left)/r.width,y:(cy-r.top)/r.height});
}

let pStart=null, moved=false, pinchDist=0, pinchScale=1;
view.addEventListener('touchstart',e=>{
  if(e.touches.length===2){
    pinchDist=Math.hypot(e.touches[0].clientX-e.touches[1].clientX,e.touches[0].clientY-e.touches[1].clientY);
    pinchScale=scale; moved=true;
  }else if(e.touches.length===1){
    pStart={x:e.touches[0].clientX,y:e.touches[0].clientY,tx,ty};
    moved=false;
  }
},{passive:false});

view.addEventListener('touchmove',e=>{
  e.preventDefault();
  if(e.touches.length===2 && pinchDist>0){
    const d=Math.hypot(e.touches[0].clientX-e.touches[1].clientX,e.touches[0].clientY-e.touches[1].clientY);
    scale=Math.max(1,Math.min(5,pinchScale*(d/pinchDist)));
    applyTransform(); moved=true;
  }else if(e.touches.length===1 && pStart){
    const dx=e.touches[0].clientX-pStart.x, dy=e.touches[0].clientY-pStart.y;
    if(Math.hypot(dx,dy)>8) moved=true;
    if(scale>1 && moved){tx=pStart.tx+dx; ty=pStart.ty+dy; applyTransform();}
  }
},{passive:false});

view.addEventListener('touchend',e=>{
  if(e.touches.length===0 && pStart && !moved){
    sendTap(pStart.x,pStart.y);
  }
  if(e.touches.length<2) pinchDist=0;
  if(e.touches.length===0) pStart=null;
});

function act(payload){fetch('/api/input',{method:'POST',headers:{'Content-Type':'application/json','X-Dev-Token':DEV},body:JSON.stringify(payload)})}
function sendTxt(){const i=document.getElementById('txt');if(!i.value)return;act({type:'text',text:i.value});i.value=''}
</script></body></html>"""

def render_screen_html() -> str:
    html = _SCREEN_TEMPLATE
    repl = {
        "__LANG__": get_lang(),
        "__SCREEN_TITLE__": t("screen.title", "PC Screen — AI Factory"),
        "__LMB_BTN__": t("screen.lmb", "LMB"),
        "__INPUT_PH__": t("screen.input_ph", "Type text on PC..."),
        "__SEND_BTN__": t("screen.send_btn", "Send"),
        "__JS_LMB__": json.dumps(t("screen.lmb", "LMB"), ensure_ascii=False),
        "__JS_RMB__": json.dumps(t("screen.rmb", "RMB"), ensure_ascii=False),
        "__JS_ECO__": json.dumps(t("screen.eco", "Eco"), ensure_ascii=False),
    }
    for k, v in repl.items():
        html = html.replace(k, v)
    return html

class _DynamicScreenHTML(str):
    def __new__(cls):
        return super().__new__(cls, render_screen_html())

    def encode(self, encoding: str = "utf-8", errors: str = "strict") -> bytes:
        return render_screen_html().encode(encoding, errors)

SCREEN_HTML = _DynamicScreenHTML()


def capture_jpeg(hd: bool = True) -> bytes:
    im = ImageGrab.grab()
    w, h = im.size
    buf = io.BytesIO()
    if hd:
        if w > 1920:
            im = im.resize((1920, int(h * 1920 / w)), Image.Resampling.LANCZOS)
        im.save(buf, format="JPEG", quality=88, subsampling=0)
    else:
        if w > 1152:
            im = im.resize((1152, int(h * 1152 / w)), Image.Resampling.BILINEAR)
        im.save(buf, format="JPEG", quality=62, optimize=True)
    return buf.getvalue()


def handle_input(data: dict) -> None:
    sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    t = data.get("type", "")
    if t in ("click", "rclick", "dbl"):
        x = int(max(0.0, min(1.0, float(data.get("x", 0)))) * sw)
        y = int(max(0.0, min(1.0, float(data.get("y", 0)))) * sh)
        user32.SetCursorPos(x, y)
        time.sleep(0.03)
        if t == "rclick":
            user32.mouse_event(0x0008, 0, 0, 0, 0); user32.mouse_event(0x0010, 0, 0, 0, 0)
        elif t == "dbl":
            for _ in range(2):
                user32.mouse_event(0x0002, 0, 0, 0, 0); user32.mouse_event(0x0004, 0, 0, 0, 0); time.sleep(0.05)
        else:
            user32.mouse_event(0x0002, 0, 0, 0, 0); user32.mouse_event(0x0004, 0, 0, 0, 0)
    elif t == "key":
        vk = VK_MAP.get(data.get("k", "").upper())
        if vk:
            user32.keybd_event(vk, 0, 0, 0); time.sleep(0.05); user32.keybd_event(vk, 0, 2, 0)
    elif t == "text":
        for ch in data.get("text", ""):
            code = ord(ch)
            user32.keybd_event(0, code, 0x0004, 0); user32.keybd_event(0, code, 0x0004 | 2, 0)
