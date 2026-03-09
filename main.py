"""
Instagram Best Caption Camille — Captions that stop people from scrolling

Setup:
  pip install -r requirements.txt
  cp .env.example .env          # add your GROQ_API_KEY
  uvicorn main:app --reload
  open http://localhost:8000
"""
import os, sqlite3
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import httpx
from dotenv import load_dotenv

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
DB_FILE      = "instagram_best_caption_camille.db"
SYSTEM_PROMPT = "\n\nFormat your response as flowing paragraphs."

app = FastAPI(title="Instagram Best Caption Camille")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ── Database ───────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS queries (
                id     INTEGER PRIMARY KEY AUTOINCREMENT,
                prompt TEXT NOT NULL,
                result TEXT,
                ts     TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.commit()

init_db()


# ── Frontend (injected HTML app) ───────────────────────────────────────────────

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Instagram Best Caption Camille</title>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;0,600;1,300;1,400&family=Karla:wght@300;400;500;600&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0;padding:0}
:root{
  --acc:#f59e0b;--acc2:#fbbf24;--bg:#0d0800;
  --text:rgba(255,255,255,.88);--muted:rgba(255,255,255,.4);--dim:rgba(255,255,255,.15);
  --line:rgba(255,255,255,.08);
  --ok:#5de8a0;--err:#f87171;
}
html{scroll-behavior:smooth}
body{font-family:'Karla',sans-serif;background:var(--bg);color:var(--text);min-height:100vh;font-size:15px;font-weight:300}

/* ── Auth overlay ─────────────────────────────────────────────────── */
#auth-overlay{
  position:fixed;inset:0;z-index:200;
  background:var(--bg);
  display:flex;align-items:center;justify-content:center;padding:24px;
}
.auth-box{width:100%;max-width:360px}
.auth-logo{
  font-family:'Cormorant Garamond',serif;
  font-size:32px;font-weight:300;font-style:italic;letter-spacing:-.5px;
  color:var(--acc);margin-bottom:4px;
}
.auth-sub{color:var(--muted);font-size:13px;margin-bottom:40px;font-weight:300;letter-spacing:.02em}
.auth-tabs{display:flex;gap:0;margin-bottom:32px;border-bottom:1px solid var(--line)}
.auth-tab{
  flex:1;padding:10px 0;text-align:center;font-size:12px;font-weight:500;
  letter-spacing:.12em;text-transform:uppercase;
  cursor:pointer;transition:all .2s;color:var(--muted);
  border:none;background:none;font-family:'Karla',sans-serif;
  border-bottom:1px solid transparent;margin-bottom:-1px;
}
.auth-tab.active{color:var(--text);border-bottom-color:var(--acc)}
.auth-field{margin-bottom:20px}
.auth-field label{display:block;font-size:10px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin-bottom:10px}
.auth-field input{
  width:100%;background:transparent;border:none;border-bottom:1px solid var(--line);
  border-radius:0;color:var(--text);padding:8px 0;font-size:15px;
  font-family:'Karla',sans-serif;font-weight:300;
  outline:none;transition:border-color .2s;
}
.auth-field input:focus{border-bottom-color:var(--acc)}
.auth-field input::placeholder{color:var(--dim)}
.auth-btn{
  width:100%;background:transparent;color:var(--acc);
  border:1px solid var(--acc);border-radius:0;padding:14px;
  font-weight:600;font-size:12px;letter-spacing:.18em;text-transform:uppercase;
  font-family:'Karla',sans-serif;cursor:pointer;transition:all .2s;margin-top:8px;
}
.auth-btn:hover{background:var(--acc);color:var(--bg)}
.auth-err{color:var(--err);font-size:11px;margin-top:12px;letter-spacing:.04em}

/* ── Setup overlay ────────────────────────────────────────────────── */
#setup-overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,.85);z-index:200;align-items:center;justify-content:center;}
#setup-local,#setup-deployed{background:var(--bg);border:1px solid var(--line);padding:48px;max-width:440px;width:90%;display:none;}
#setup-key-input{width:100%;background:transparent;border:none;border-bottom:1px solid var(--line);color:var(--text);padding:10px 0;font-size:14px;outline:none;margin-bottom:20px;font-family:'Karla',sans-serif;box-sizing:border-box;}

/* ── API key banner ───────────────────────────────────────────────── */
#apikey-banner{display:none;border-bottom:1px solid rgba(248,113,113,.2);padding:10px 40px;font-size:11px;color:var(--err);align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;letter-spacing:.05em}
#apikey-banner input{background:transparent;border:none;border-bottom:1px solid rgba(248,113,113,.3);color:var(--text);padding:5px 0;font-size:12px;font-family:'Karla',sans-serif;width:250px;outline:none;}
#apikey-banner button{background:transparent;color:var(--err);border:1px solid var(--err);padding:5px 14px;font-size:11px;cursor:pointer;font-family:'Karla',sans-serif;font-weight:600;letter-spacing:.08em;text-transform:uppercase;}

/* ── Header ───────────────────────────────────────────────────────── */
header{
  position:sticky;top:0;z-index:100;
  display:flex;align-items:center;justify-content:space-between;
  padding:16px 40px;border-bottom:1px solid var(--line);
  background:var(--bg);
}
.logo{font-family:'Cormorant Garamond',serif;font-size:20px;font-weight:300;font-style:italic;color:var(--acc);letter-spacing:-.3px}
.mode-badge{font-size:9px;letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}
.hdr-right{display:flex;align-items:center;gap:20px}
.user-chip{display:flex;align-items:center;gap:10px;font-size:11px;color:var(--muted);letter-spacing:.06em}
.user-avatar{width:24px;height:24px;border-radius:50%;border:1px solid var(--acc);color:var(--acc);display:flex;align-items:center;justify-content:center;font-size:10px;font-weight:600}
.btn-logout{font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);cursor:pointer;background:none;border:none;font-family:'Karla',sans-serif;font-weight:600;transition:color .15s}
.btn-logout:hover{color:var(--err)}

/* ── Layout ───────────────────────────────────────────────────────── */
.wrap{max-width:680px;margin:0 auto;padding:80px 40px 100px}

/* ── Hero ─────────────────────────────────────────────────────────── */
.hero{margin-bottom:72px;padding-bottom:56px;border-bottom:1px solid var(--line)}
.hero-num{font-size:10px;letter-spacing:.2em;text-transform:uppercase;color:var(--acc);margin-bottom:24px;opacity:.7}
.hero h1{
  font-family:'Cormorant Garamond',serif;
  font-size:clamp(44px,8vw,80px);font-weight:300;
  line-height:1.05;letter-spacing:-2px;margin-bottom:24px;
}
.hero h1 em{font-style:italic;color:var(--acc)}
.hero p{color:var(--muted);font-size:16px;line-height:1.85;font-weight:300;max-width:480px}

/* ── Sections (replace cards) ─────────────────────────────────────── */
.section{padding:48px 0;border-bottom:1px solid var(--line)}
.section:last-child{border:none}
.section-num{font-size:9px;letter-spacing:.2em;text-transform:uppercase;color:var(--muted);margin-bottom:20px}
.section-title{font-family:'Cormorant Garamond',serif;font-size:22px;font-weight:300;letter-spacing:-.3px;margin-bottom:32px;color:var(--text)}

/* ── Fields ───────────────────────────────────────────────────────── */
.field{margin-bottom:28px}
.field:last-child{margin-bottom:0}
.field label{
  display:block;font-size:10px;font-weight:600;letter-spacing:.16em;
  text-transform:uppercase;color:var(--muted);margin-bottom:10px;
}
.field input[type=text],
.field textarea,
.field select{
  width:100%;background:transparent;border:none;
  border-bottom:1px solid var(--line);border-radius:0;
  color:var(--text);padding:10px 0;font-size:15px;
  font-family:'Karla',sans-serif;font-weight:300;
  outline:none;transition:border-color .25s;
  appearance:none;
}
.field input[type=text]:focus,
.field textarea:focus,
.field select:focus{border-bottom-color:var(--acc)}
.field input::placeholder,.field textarea::placeholder{color:var(--dim)}
.field textarea{resize:none;min-height:100px;line-height:1.7}
.field select{cursor:pointer;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='10' viewBox='0 0 24 24' fill='none' stroke='rgba(255,255,255,.3)' stroke-width='2'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 0 center;padding-right:20px}
.field select option{background:var(--bg)}

/* ── Buttons ──────────────────────────────────────────────────────── */
.btn-row{display:flex;align-items:center;gap:16px;margin-top:36px;flex-wrap:wrap}
.btn-primary{
  font-family:'Karla',sans-serif;font-size:11px;font-weight:600;
  letter-spacing:.18em;text-transform:uppercase;
  background:var(--acc);color:var(--bg);
  border:none;padding:13px 32px;
  cursor:pointer;transition:all .2s;display:inline-flex;align-items:center;gap:8px;
}
.btn-primary:hover{opacity:.85}
.btn-primary:disabled{opacity:.3;cursor:not-allowed}
.btn-ghost{
  font-family:'Karla',sans-serif;font-size:11px;font-weight:600;
  letter-spacing:.14em;text-transform:uppercase;
  background:transparent;color:var(--muted);border:1px solid var(--line);
  padding:13px 24px;cursor:pointer;transition:all .2s;
}
.btn-ghost:hover{color:var(--text);border-color:var(--muted)}
.hint{font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:var(--dim)}

/* ── Loading ──────────────────────────────────────────────────────── */
.loading{display:none;align-items:center;gap:12px;margin-top:20px;color:var(--muted);font-size:11px;letter-spacing:.1em;text-transform:uppercase}
.spin{width:14px;height:14px;flex-shrink:0;border:1.5px solid var(--line);border-top-color:var(--acc);border-radius:50%;animation:spin .7s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}

/* ── Result ───────────────────────────────────────────────────────── */
#result-card{display:none}
.result-hd{display:flex;align-items:center;justify-content:space-between;margin-bottom:20px}
.result-lbl{font-family:'Cormorant Garamond',serif;font-size:22px;font-weight:300;letter-spacing:-.3px;color:var(--text)}
.copy-btn{display:inline-flex;align-items:center;gap:5px;font-size:9px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);background:none;border:none;cursor:pointer;transition:all .15s;font-family:'Karla',sans-serif}
.copy-btn:hover{color:var(--acc)}
.copy-btn.copied{color:var(--ok)}
.result-text{
  font-size:16px;line-height:1.9;white-space:pre-wrap;color:var(--text);
  font-weight:300;padding:0;
  border-left:2px solid var(--acc);padding-left:24px;
  animation:slideIn .3s ease;
}
.result-list{list-style:none;display:flex;flex-direction:column;gap:0}
.result-list li{padding:16px 0;border-bottom:1px solid var(--line);font-size:15px;line-height:1.75;color:var(--text);font-weight:300;animation:slideIn .25s ease both;display:flex;gap:16px;align-items:baseline}
.result-list li strong{color:var(--acc);font-family:'Cormorant Garamond',serif;font-size:18px;font-weight:300;font-style:italic}
.result-list .item-num{font-family:'Cormorant Garamond',serif;font-size:13px;color:var(--acc);opacity:.5;flex-shrink:0;min-width:20px}
.result-steps{display:flex;flex-direction:column;gap:0}
.result-step{display:flex;gap:24px;padding:20px 0;border-bottom:1px solid var(--line);animation:slideIn .25s ease both}
.step-num{font-family:'Cormorant Garamond',serif;font-size:40px;font-weight:300;color:var(--acc);opacity:.3;line-height:1;min-width:32px;flex-shrink:0}
.step-body{font-size:15px;line-height:1.75;color:var(--text);font-weight:300;padding-top:4px}
.step-body strong{display:block;font-weight:500;margin-bottom:4px;font-size:14px;letter-spacing:.04em;color:var(--muted);text-transform:uppercase}
.result-actions-bar{display:flex;gap:14px;margin-top:28px;flex-wrap:wrap}
.result-action-btn{display:inline-flex;align-items:center;gap:5px;background:transparent;border:none;color:var(--muted);padding:0;font-size:10px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;cursor:pointer;transition:color .15s;font-family:'Karla',sans-serif}
.result-action-btn:hover{color:var(--acc)}
@keyframes slideIn{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:translateX(0)}}

/* ── History ──────────────────────────────────────────────────────── */
.history-empty{color:var(--dim);font-size:12px;letter-spacing:.06em;padding:8px 0}
.history-item{padding:16px 0;border-bottom:1px solid var(--line);display:grid;grid-template-columns:1fr auto;gap:12px;align-items:start;cursor:pointer;transition:opacity .15s}
.history-item:last-child{border:none}
.history-item:hover{opacity:.65}
.hi-prompt{font-size:12px;color:var(--muted);margin-bottom:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;letter-spacing:.03em}
.hi-preview{font-size:12px;color:var(--dim);line-height:1.6;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.hi-time{font-size:9px;color:var(--dim);white-space:nowrap;letter-spacing:.06em;text-transform:uppercase}
.hi-del{background:none;border:none;color:var(--dim);cursor:pointer;font-size:12px;padding:0 4px;line-height:1;transition:color .15s;font-family:'Karla',sans-serif}
.hi-del:hover{color:var(--err)}

/* ── Footer ───────────────────────────────────────────────────────── */
footer{margin-top:80px;padding-top:24px;border-top:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
.foot-note{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim)}
.foot-links{display:flex;gap:20px}
.foot-links a{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim);text-decoration:none;transition:color .15s}
.foot-links a:hover{color:var(--muted)}

@media(max-width:600px){.wrap{padding:48px 20px 60px}.hero h1{font-size:44px}.hero{margin-bottom:48px;padding-bottom:40px}header{padding:14px 20px}.auth-box{padding:24px 0}}
</style>
</head>
<body>

<div id="auth-overlay">
  <div class="auth-box">
    <div class="auth-logo">Instagram Best Caption Camille</div>
    <div class="auth-sub">Captions that stop people from scrolling</div>
    <div class="auth-tabs">
      <button class="auth-tab active" onclick="switchTab('login')">Log in</button>
      <button class="auth-tab" onclick="switchTab('signup')">Sign up</button>
    </div>
    <div id="login-form">
      <div class="auth-field"><label>Email</label><input type="email" id="login-email" placeholder="you@example.com"></div>
      <div class="auth-field"><label>Password</label><input type="password" id="login-pw" placeholder="••••••••"></div>
      <button class="auth-btn" onclick="login()">Log in</button>
    </div>
    <div id="signup-form" style="display:none">
      <div class="auth-field"><label>Name</label><input type="text" id="signup-name" placeholder="Jane Smith"></div>
      <div class="auth-field"><label>Email</label><input type="email" id="signup-email" placeholder="you@example.com"></div>
      <div class="auth-field"><label>Password</label><input type="password" id="signup-pw" placeholder="Min 6 characters"></div>
      <button class="auth-btn" onclick="signup()">Create account</button>
    </div>
    <div class="auth-err" id="auth-err"></div>
  </div>
</div>

<div id="setup-overlay" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,.9);z-index:200;align-items:center;justify-content:center;">
  <div id="setup-local" style="background:var(--bg);border:1px solid var(--line);padding:48px;max-width:440px;width:90%;display:none;">
    <p style="font-size:10px;letter-spacing:.2em;text-transform:uppercase;color:var(--acc);margin-bottom:20px">Setup Required</p>
    <h2 style="font-family:'Cormorant Garamond',serif;font-size:28px;font-weight:300;margin-bottom:12px;">One-time setup</h2>
    <p style="color:var(--muted);font-size:14px;line-height:1.75;margin-bottom:8px;font-weight:300">Paste your free Groq API key.</p>
    <p style="margin-bottom:28px;"><a href="https://console.groq.com" target="_blank" style="color:var(--acc);font-size:12px;letter-spacing:.08em;text-transform:uppercase;font-weight:600;">Get a key →</a></p>
    <input id="setup-key-input" type="password" placeholder="gsk_..." style="width:100%;background:transparent;border:none;border-bottom:1px solid var(--line);color:var(--text);padding:10px 0;font-size:14px;outline:none;margin-bottom:20px;font-family:'Karla',sans-serif;box-sizing:border-box;">
    <div id="setup-err" style="color:var(--err);font-size:12px;margin-bottom:14px;min-height:18px;"></div>
    <button onclick="saveSetupKey()" style="width:100%;background:var(--acc);color:var(--bg);border:none;padding:14px;font-weight:600;font-size:11px;letter-spacing:.18em;text-transform:uppercase;cursor:pointer;font-family:'Karla',sans-serif;">Save &amp; Start</button>
  </div>
  <div id="setup-deployed" style="background:var(--bg);border:1px solid var(--line);padding:48px;max-width:440px;width:90%;display:none;">
    <p style="font-size:10px;letter-spacing:.2em;text-transform:uppercase;color:var(--err);margin-bottom:20px">Configuration Error</p>
    <h2 style="font-family:'Cormorant Garamond',serif;font-size:28px;font-weight:300;margin-bottom:12px;">App not configured</h2>
    <p style="color:var(--muted);font-size:14px;line-height:1.75;font-weight:300;margin-bottom:24px">Add <code style="color:var(--acc)">GROQ_API_KEY</code> as an environment variable in your hosting dashboard.</p>
    <a href="https://console.groq.com" target="_blank" style="display:inline-block;background:var(--acc);color:var(--bg);text-decoration:none;padding:12px 28px;font-weight:600;font-size:11px;letter-spacing:.14em;text-transform:uppercase;">Get a free key</a>
  </div>
</div>

<div id="apikey-banner">
  <span>API key required</span>
  <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
    <input type="password" id="apikey-input" placeholder="gsk_...">
    <button onclick="saveApiKey()">Save</button>
    <a href="https://console.groq.com" target="_blank" style="font-size:10px;color:var(--muted);text-decoration:none;letter-spacing:.08em;text-transform:uppercase">Get free key →</a>
  </div>
</div>

<header id="main-header" style="display:none">
  <div style="display:flex;align-items:center;gap:16px">
    <div class="logo">Instagram Best Caption Camille</div>
    <div class="mode-badge" id="mode-badge">HTML App</div>
  </div>
  <div class="hdr-right">
    <div class="user-chip">
      <div class="user-avatar" id="user-avatar">?</div>
      <span id="user-name"></span>
    </div>
    <button class="btn-logout" onclick="logout()">Log out</button>
  </div>
</header>

<div class="wrap" id="main-app" style="display:none">
  <div class="hero">
    <div class="hero-num">01 — AI Tool</div>
    <h1><em>Instagram Best Caption Camille</em><br>Captions that stop people from scrolling</h1>
    <p>Describe your photo and audience. Get 5 caption options with hashtag suggestions. Built for users.</p>
  </div>

  <div class="section" id="input-card">
    <div class="section-num">02 — Inputs</div>
    <div class="section-title">What do you need?</div>
        <div class="field">
      <label for="field-photo_description">photo description</label>
      <input type="text" id="field-photo_description" placeholder="" required>
    </div>
    <div class="field">
      <label for="field-brand_voice">brand voice</label>
      <input type="text" id="field-brand_voice" placeholder="">
    </div>
    <div class="field">
      <label for="field-audience">audience</label>
      <input type="text" id="field-audience" placeholder="">
    </div>
    <div class="btn-row">
      <button class="btn-primary" onclick="generate()" id="gen-btn">Generate</button>
      <button class="btn-ghost" onclick="clearForm()">Clear</button>
      <span class="hint">Ctrl + Enter</span>
    </div>
    <div class="loading" id="loading">
      <div class="spin"></div>
      <span id="loading-text">Generating</span>
    </div>
  </div>

  <div class="section" id="result-card">
    <div class="section-num">03 — Output</div>
    <div class="result-hd">
      <div class="result-lbl">Result</div>
      <button class="copy-btn" id="copy-btn" onclick="copyResult()">Copy</button>
    </div>
    <div id="result-content"></div>
    <div class="result-actions-bar">
      <button class="result-action-btn" onclick="regenerate()">Regenerate</button>
      <button class="result-action-btn" onclick="improveResult()">Improve</button>
      <button class="result-action-btn" onclick="differentStyle()">Restyle</button>
    </div>
  </div>

  <div class="section" id="history-section">
    <div class="section-num">04 — History</div>
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:20px">
      <div class="section-title" style="margin-bottom:0">Past generations</div>
      <button class="result-action-btn" onclick="clearHistory()">Clear all</button>
    </div>
    <div id="history-list"><div class="history-empty">No history yet.</div></div>
  </div>

  <footer>
    <div class="foot-note">Instagram Best Caption Camille · Groq llama-3.3-70b</div>
    <div class="foot-links">
      <a href="#" onclick="logout();return false">Log out</a>
      
    </div>
  </footer>
</div>

<script>
const APP={name:'Instagram Best Caption Camille',mode:'fastapi',auth:false,systemPrompt:"\\n\\nFormat your response as flowing paragraphs.",promptTemplate:"photo description: {{photo_description}}\\nbrand voice: {{brand_voice}}\\naudience: {{audience}}",resultFormat:'list',resultConfig:{"label": "Result", "copyable": true},inputs:[{"id": "photo_description", "label": "photo description", "type": "text", "placeholder": "", "required": true, "options": []}, {"id": "brand_voice", "label": "brand voice", "type": "text", "placeholder": "", "required": false, "options": []}, {"id": "audience", "label": "audience", "type": "text", "placeholder": "", "required": false, "options": []}]};
const USERS_KEY=APP.name+':users',SESSION_KEY=APP.name+':session';
function getUsers(){try{return JSON.parse(localStorage.getItem(USERS_KEY)||'{}')}catch{return{}}}
function getSession(){try{return JSON.parse(localStorage.getItem(SESSION_KEY)||'null')}catch{return null}}
function saveSession(s){localStorage.setItem(SESSION_KEY,JSON.stringify(s))}
function switchTab(tab){document.getElementById('login-form').style.display=tab==='login'?'':'none';document.getElementById('signup-form').style.display=tab==='signup'?'':'none';document.querySelectorAll('.auth-tab').forEach((t,i)=>t.classList.toggle('active',i===(tab==='login'?0:1)));document.getElementById('auth-err').textContent=''}
function signup(){const name=document.getElementById('signup-name').value.trim(),email=document.getElementById('signup-email').value.trim().toLowerCase(),pw=document.getElementById('signup-pw').value;if(!name||!email||!pw){setAuthErr('All fields required.');return}if(pw.length<6){setAuthErr('Password must be 6+ characters.');return}const users=getUsers();if(users[email]){setAuthErr('Account exists. Log in instead.');return}users[email]={name,pw,created:Date.now()};localStorage.setItem(USERS_KEY,JSON.stringify(users));saveSession({email,name});onLoggedIn({email,name})}
function login(){const email=document.getElementById('login-email').value.trim().toLowerCase(),pw=document.getElementById('login-pw').value;if(!email||!pw){setAuthErr('Enter your email and password.');return}const users=getUsers();if(!users[email]||users[email].pw!==pw){setAuthErr('Incorrect email or password.');return}const session={email,name:users[email].name};saveSession(session);onLoggedIn(session)}
function logout(){localStorage.removeItem(SESSION_KEY);document.getElementById('auth-overlay').style.display='flex';document.getElementById('main-header').style.display='none';document.getElementById('main-app').style.display='none';document.getElementById('auth-err').textContent='';document.getElementById('login-email').value='';document.getElementById('login-pw').value=''}
function setAuthErr(msg){document.getElementById('auth-err').textContent=msg}
function onLoggedIn(session){document.getElementById('auth-overlay').style.display='none';document.getElementById('main-header').style.display='flex';document.getElementById('main-app').style.display='block';document.getElementById('user-name').textContent=session.name.split(' ')[0];document.getElementById('user-avatar').textContent=session.name[0].toUpperCase();checkApiKey();renderHistory()}
function checkApiKey(){if(APP.mode!=='html')return;const key=localStorage.getItem(APP.name+':apikey')||'';document.getElementById('apikey-banner').style.display=key?'none':'flex';if(key)document.getElementById('apikey-input').value=key}
function saveApiKey(){const key=document.getElementById('apikey-input').value.trim();if(!key)return;localStorage.setItem(APP.name+':apikey',key);document.getElementById('apikey-banner').style.display='none'}
function buildPrompt(){let prompt=APP.promptTemplate;for(const inp of APP.inputs){const el=document.getElementById('field-'+inp.id);const val=el?el.value.trim():'';if(inp.required&&!val)throw new Error(`Please fill in "${inp.label}"`);prompt=prompt.replace(new RegExp('\\\\{\\\\{'+inp.id+'\\\\}\\\\}','g'),val||'(not specified)')}return prompt}
async function callGroq(userPrompt){if(APP.mode==='html'){const key=localStorage.getItem(APP.name+':apikey')||'';if(!key)throw new Error('Please enter your Groq API key above.');const r=await fetch('https://api.groq.com/openai/v1/chat/completions',{method:'POST',headers:{'Authorization':'Bearer '+key,'Content-Type':'application/json'},body:JSON.stringify({model:'llama-3.3-70b-versatile',messages:[{role:'system',content:APP.systemPrompt},{role:'user',content:userPrompt}],max_tokens:1500})});if(!r.ok){const e=await r.json().catch(()=>({}));throw new Error(e?.error?.message||'Groq API error '+r.status)}const d=await r.json();return d.choices[0].message.content}else{const r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:userPrompt})});if(!r.ok){const e=await r.json().catch(()=>({}));if(e?.detail==='NO_KEY'){showSetup();throw new Error('__SILENT__')}throw new Error(e?.detail||'Server error '+r.status)}const d=await r.json();return d.result}}
let lastResult='',lastPrompt='';
async function generate(){let prompt;try{prompt=buildPrompt()}catch(e){showErr(e.message);return}lastPrompt=prompt;setLoading(true);document.getElementById('result-card').style.display='none';try{const result=await callGroq(prompt);lastResult=result;renderResult(result);saveToHistory(prompt,result);renderHistory()}catch(e){if(e.message!=='__SILENT__')showErr(e.message)}finally{setLoading(false)}}
function renderResult(text){const card=document.getElementById('result-card');const content=document.getElementById('result-content');card.style.display='block';card.scrollIntoView({behavior:'smooth',block:'nearest'});if(APP.resultFormat==='text'){content.innerHTML=`<div class="result-text">${esc(text)}</div>`}else if(APP.resultFormat==='list'){const items=parseList(text);const ul=document.createElement('ul');ul.className='result-list';items.forEach((item,i)=>{const li=document.createElement('li');li.style.animationDelay=(i*0.05)+'s';const lines=item.trim().split('\\n');if(lines.length>1){li.innerHTML=`<span class="item-num">${i+1}</span><div><strong>${esc(lines[0])}</strong>${esc(lines.slice(1).join('\\n'))}</div>`}else{li.innerHTML=`<span class="item-num">${i+1}</span>${esc(item)}`}ul.appendChild(li)});content.innerHTML='';content.appendChild(ul)}else if(APP.resultFormat==='steps'){const steps=parseSteps(text);const wrap=document.createElement('div');wrap.className='result-steps';steps.forEach((step,i)=>{const div=document.createElement('div');div.className='result-step';div.style.animationDelay=(i*0.06)+'s';div.innerHTML=`<div class="step-num">${String(i+1).padStart(2,'0')}</div><div class="step-body">${formatStepBody(step)}</div>`;wrap.appendChild(div)});content.innerHTML='';content.appendChild(wrap)}}
function parseList(text){const numbered=text.match(/^\\d+[\\.\\)]\\s+.+/mg);if(numbered&&numbered.length>=2){const items=[];let cur='';for(const line of text.split('\\n')){if(/^\\d+[\\.\\)]\\s/.test(line)){if(cur)items.push(cur.trim());cur=line.replace(/^\\d+[\\.\\)]\\s+/,'')}else if(cur){cur+='\\n'+line}}if(cur)items.push(cur.trim());return items.filter(Boolean)}const blocks=text.split(/\\n{2,}/).filter(b=>b.trim());if(blocks.length>=2)return blocks;return text.split('\\n').filter(l=>l.trim())}
function parseSteps(text){const numbered=[];let cur='';for(const line of text.split('\\n')){if(/^\\d+[\\.\\)]\\s/.test(line)||/^\\*\\*[\\w]/.test(line)){if(cur.trim())numbered.push(cur.trim());cur=line.replace(/^\\d+[\\.\\)]\\s+/,'').replace(/^\\*\\*/,'').replace(/\\*\\*$/,'')}else{cur+='\\n'+line}}if(cur.trim())numbered.push(cur.trim());if(numbered.length>=2)return numbered;return text.split(/\\n{2,}/).filter(b=>b.trim())}
function formatStepBody(text){return esc(text).replace(/\\*\\*(.+?)\\*\\*/g,'<strong>$1</strong>')}
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\\n/g,'<br>')}
async function copyResult(){try{await navigator.clipboard.writeText(lastResult);const btn=document.getElementById('copy-btn');btn.textContent='Copied';btn.classList.add('copied');setTimeout(()=>{btn.textContent='Copy';btn.classList.remove('copied')},2000)}catch{}}
const HIST_KEY=APP.name+':history';
function loadHistory(){try{return JSON.parse(localStorage.getItem(HIST_KEY)||'[]')}catch{return[]}}
function saveToHistory(prompt,result){const hist=loadHistory();hist.unshift({id:Date.now(),prompt:prompt.substring(0,120),result,ts:new Date().toLocaleString()});localStorage.setItem(HIST_KEY,JSON.stringify(hist.slice(0,50)))}
function deleteHistoryItem(id){const hist=loadHistory().filter(h=>h.id!==id);localStorage.setItem(HIST_KEY,JSON.stringify(hist));renderHistory()}
function clearHistory(){localStorage.removeItem(HIST_KEY);renderHistory()}
function renderHistory(){const hist=loadHistory();const el=document.getElementById('history-list');if(!hist.length){el.innerHTML='<div class="history-empty">No history yet.</div>';return}el.innerHTML=hist.map(h=>`<div class="history-item" onclick="loadHistoryItem(${h.id})"><div><div class="hi-prompt">${esc(h.prompt)}</div><div class="hi-preview">${esc((h.result||'').substring(0,100))}</div></div><div style="display:flex;flex-direction:column;align-items:flex-end;gap:4px"><span class="hi-time">${h.ts}</span><button class="hi-del" onclick="event.stopPropagation();deleteHistoryItem(${h.id})" title="Delete">✕</button></div></div>`).join('')}
function loadHistoryItem(id){const item=loadHistory().find(h=>h.id===id);if(!item)return;lastResult=item.result;renderResult(item.result)}
function setLoading(on){document.getElementById('gen-btn').disabled=on;document.getElementById('loading').style.display=on?'flex':'none'}
function showErr(msg){alert(msg)}
function clearForm(){APP.inputs.forEach(inp=>{const el=document.getElementById('field-'+inp.id);if(el)el.value=''});document.getElementById('result-card').style.display='none'}
document.addEventListener('keydown',e=>{if(e.ctrlKey&&e.key==='Enter'&&document.getElementById('main-app').style.display!=='none')generate()});
async function regenerate(){if(!lastPrompt)return;setLoading(true);document.getElementById('result-card').style.display='none';try{const result=await callGroq(lastPrompt);lastResult=result;renderResult(result);saveToHistory(lastPrompt,result);renderHistory()}catch(e){if(e.message!=='__SILENT__')showErr(e.message)}finally{setLoading(false)}}
async function improveResult(){if(!lastResult)return;setLoading(true);document.getElementById('result-card').style.display='none';const p='Improve and expand this result:\\n\\n'+lastResult;try{const result=await callGroq(p);lastResult=result;renderResult(result);saveToHistory(p,result);renderHistory()}catch(e){if(e.message!=='__SILENT__')showErr(e.message)}finally{setLoading(false)}}
async function differentStyle(){if(!lastResult)return;setLoading(true);document.getElementById('result-card').style.display='none';const p='Rewrite in a completely different style and format:\\n\\n'+lastResult;try{const result=await callGroq(p);lastResult=result;renderResult(result);saveToHistory(p,result);renderHistory()}catch(e){if(e.message!=='__SILENT__')showErr(e.message)}finally{setLoading(false)}}
function showSetup(){const overlay=document.getElementById('setup-overlay');const isLocal=location.hostname==='localhost'||location.hostname==='127.0.0.1';document.getElementById('setup-local').style.display=isLocal?'block':'none';document.getElementById('setup-deployed').style.display=isLocal?'none':'block';overlay.style.display='flex';if(isLocal)setTimeout(()=>document.getElementById('setup-key-input').focus(),100)}
async function saveSetupKey(){const key=document.getElementById('setup-key-input').value.trim();const errEl=document.getElementById('setup-err');errEl.textContent='';if(!key){errEl.textContent='Please paste your API key.';return}if(!key.startsWith('gsk_')){errEl.textContent="Groq keys start with gsk_";return}try{const r=await fetch('/api/setup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({api_key:key})});if(!r.ok){const e=await r.json().catch(()=>({}));errEl.textContent=e?.detail||'Error saving key.';return}document.getElementById('setup-overlay').style.display='none'}catch(e){errEl.textContent='Could not save key: '+e.message}}
(function init(){if(typeof __LP_PREVIEW__!=='undefined'&&__LP_PREVIEW__){const s={email:'preview@launchpad.app',name:'Preview'};saveSession(s);onLoggedIn(s);return}if(!APP.auth){document.getElementById('auth-overlay').style.display='none';document.getElementById('main-header').style.display='flex';document.getElementById('main-app').style.display='block';const bl=document.querySelector('.btn-logout');if(bl)bl.style.display='none';if(APP.mode==='fastapi'){fetch('/api/health').then(r=>r.json()).then(d=>{if(!d.ai_ready)showSetup()}).catch(()=>{})}return}const session=getSession();if(session){onLoggedIn(session);if(APP.mode==='fastapi'){fetch('/api/health').then(r=>r.json()).then(d=>{if(!d.ai_ready)showSetup()}).catch(()=>{})}}})();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE


# ── API ────────────────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    prompt: str

class SetupRequest(BaseModel):
    api_key: str

@app.post("/api/setup")
def setup(req: SetupRequest):
    """Write the API key to .env so user never has to touch a file."""
    key = req.api_key.strip()
    if not key.startswith("gsk_"):
        raise HTTPException(400, detail="Invalid key. Groq keys start with gsk_")
    # Write .env file
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    with open(env_path, "w") as f:
        f.write("GROQ_API_KEY=" + key + chr(10))
    # Reload into current process
    os.environ["GROQ_API_KEY"] = key
    global GROQ_API_KEY
    GROQ_API_KEY = key
    return {"ok": True}

@app.post("/api/generate")
async def generate(req: GenerateRequest):
    if not GROQ_API_KEY:
        raise HTTPException(400, detail="NO_KEY")
    async with httpx.AsyncClient(timeout=40) as client:
        r = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
            json={
                "model": "llama-3.3-70b-versatile",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": req.prompt},
                ],
                "max_tokens": 1500,
            },
        )
        r.raise_for_status()
        result = r.json()["choices"][0]["message"]["content"]
    with get_db() as conn:
        conn.execute("INSERT INTO queries (prompt, result) VALUES (?, ?)", (req.prompt, result))
        conn.commit()
    return {"result": result}

@app.get("/api/history")
def history():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, prompt, result, ts FROM queries ORDER BY ts DESC LIMIT 20"
        ).fetchall()
    return [dict(r) for r in rows]

@app.get("/api/health")
def health():
    return {"status": "ok", "app": "Instagram Best Caption Camille", "ai_ready": bool(GROQ_API_KEY)}

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
