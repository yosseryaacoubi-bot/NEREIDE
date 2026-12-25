import html
import re
import streamlit as st
import streamlit.components.v1 as components

# Identité visuelle : océan nocturne, violet électrique et or.
CYAN, TEAL, SAND, CORAL = "#55E7F2", "#18B6B0", "#F5C65D", "#FF718D"
VIOLET, GOLD, INK = "#A78BFA", "#F6C85F", "#07101F"
PHOTO = "https://commons.wikimedia.org/wiki/Special:FilePath/MSC_Splendida_Marseille.jpg?width=1600"
CREDIT = ("Photo du MSC Splendida : Didier Duforest (Altona), [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:MSC_Splendida_Marseille.jpg), "
          "[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Image redimensionnée.")

CSS = '''<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root{--bg:#07101f;--panel:#101d32;--panel2:#14233b;--line:rgba(167,139,250,.25);--gold:#f6c85f;--violet:#a78bfa;--cyan:#55e7f2;--muted:#9aacc6}
.stApp{background:radial-gradient(ellipse at 78% -12%,rgba(119,73,190,.28),transparent 38%),radial-gradient(ellipse at 5% 35%,rgba(20,126,157,.16),transparent 35%),linear-gradient(145deg,#060d1b,#091629 58%,#0a1224);font-family:'Barlow',sans-serif;color:#edf4ff}
[data-testid=stHeader]{background:rgba(5,12,25,.76)}
[data-testid=stSidebar]{background:linear-gradient(180deg,#080f20,#11152c 65%,#0b1830);border-right:1px solid rgba(167,139,250,.28)}
[data-testid=stSidebar] [data-testid=stMarkdownContainer] p{color:#c3cde0}
[data-testid=stSidebar] [aria-current=page]{background:linear-gradient(90deg,rgba(167,139,250,.23),rgba(85,231,242,.08));border-left:3px solid var(--gold);border-radius:0 10px 10px 0}
h1,h2,h3,[data-testid=stMetricLabel]{font-family:'Space Grotesk',sans-serif!important;letter-spacing:-.025em}
h1{font-size:clamp(2rem,4vw,3.1rem)!important;font-weight:700!important;background:linear-gradient(95deg,#fff 8%,#c9b6ff 52%,#f6d477 92%);-webkit-background-clip:text;-webkit-text-fill-color:transparent;animation:rise .65s ease-out both}
h2{color:#e8e5ff!important;font-weight:650!important}h3{color:#f6d477!important}
.stButton>button,.stDownloadButton>button{border:1px solid rgba(246,200,95,.6);border-radius:12px;background:linear-gradient(105deg,#7953c9,#a879df 55%,#b78a42);color:#fff;font-weight:700;box-shadow:0 8px 26px rgba(112,72,180,.2);transition:transform .2s,box-shadow .2s}
.stButton>button:hover,.stDownloadButton>button:hover{transform:translateY(-2px);box-shadow:0 12px 32px rgba(167,139,250,.32);border-color:#ffe19a;color:white}
[data-testid=stMetric]{background:linear-gradient(145deg,rgba(24,39,66,.96),rgba(17,25,47,.96));border:1px solid rgba(167,139,250,.24);border-top:2px solid var(--gold);padding:15px 17px;border-radius:15px;box-shadow:0 12px 28px rgba(0,0,0,.16)}
[data-testid=stMetricLabel]{color:#b9c5dc!important}[data-testid=stMetricValue]{color:#fff!important;font-family:'Space Grotesk',sans-serif}
[data-testid=stExpander]{border:1px solid rgba(167,139,250,.22);border-radius:13px;background:rgba(15,28,49,.6)}
[data-testid=stDataFrame],[data-testid=stTable]{border:1px solid rgba(167,139,250,.2);border-radius:12px;overflow:hidden}
[data-testid=stAlert]{border-radius:12px}
hr{border-color:rgba(167,139,250,.24)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px;margin:.7rem 0 1.25rem}
.k{position:relative;overflow:hidden;min-height:100px;padding:15px 16px;border-radius:15px;background:linear-gradient(145deg,rgba(25,39,68,.98),rgba(13,23,43,.98));border:1px solid rgba(167,139,250,.26);border-top:2px solid #f6c85f;box-shadow:0 12px 28px rgba(0,0,0,.18);animation:rise .55s ease-out both}
.k:after{content:'';position:absolute;width:90px;height:90px;border-radius:50%;right:-38px;bottom:-48px;background:rgba(167,139,250,.13);filter:blur(2px)}
.k span,.k small{display:block;color:#aabbd4;position:relative;z-index:1}.k span{font-size:.78rem;text-transform:uppercase;letter-spacing:.09em;font-weight:700}.k b{display:block;margin:5px 0 2px;color:#fff;font:700 1.75rem 'Space Grotesk',sans-serif;position:relative;z-index:1}.k small{font-size:.75rem;color:#d4c7ff}
.hero{position:relative;min-height:370px;border-radius:24px;overflow:hidden;background-size:cover;background-position:center 48%;border:1px solid rgba(246,200,95,.42);box-shadow:0 22px 55px rgba(0,0,0,.34);display:flex;align-items:flex-end;margin:.2rem 0 1rem}
.hero:before{content:'';position:absolute;inset:0;background:linear-gradient(90deg,rgba(4,9,21,.94),rgba(8,15,33,.63) 52%,rgba(15,13,34,.12)),linear-gradient(0deg,rgba(5,10,22,.85),transparent 70%)}
.hero-content{position:relative;z-index:1;padding:34px 38px;max-width:760px}.hero-kicker{color:#f6d477;font-weight:800;letter-spacing:.2em;text-transform:uppercase;font-size:.76rem}.hero-title{font:700 clamp(2.4rem,6vw,4.8rem)/.98 'Space Grotesk',sans-serif;color:white;letter-spacing:-.055em;margin:12px 0}.hero-sub{font-size:1.08rem;line-height:1.55;color:#dce7f8;max-width:650px}.hero-line{width:88px;height:3px;background:linear-gradient(90deg,#a78bfa,#f6c85f);margin:18px 0}
.sea{height:4px;border-radius:8px;background:linear-gradient(90deg,#55e7f2,#a78bfa,#f6c85f,#55e7f2);background-size:240% 100%;animation:shimmer 5s linear infinite;margin:.5rem 0 1rem}
.section-tag{display:inline-block;padding:5px 10px;border:1px solid rgba(246,200,95,.45);border-radius:30px;color:#f6d477;font-size:.72rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase}
@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
@keyframes shimmer{to{background-position:240% 0}}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation:none!important;transition:none!important}}
</style>'''

_NUM = re.compile(r'^([^0-9+\-]*)([+\-]?[0-9][0-9,]*(?:\.[0-9]+)?)(.*)$')
def kpis(items):
    cards=[]
    for label,value,detail in items:
        raw=str(value); m=_NUM.match(raw)
        if m:
            prefix,num,suffix=m.groups(); target=float(num.replace(',',''))
            decimals=len(num.split('.',1)[1]) if '.' in num else 0
            display=f'<span class="count" data-target="{target}" data-decimals="{decimals}">0</span>'
            value_html=prefix+display+suffix
        else: value_html=html.escape(raw)
        cards.append(f'<div class="k"><span>{html.escape(str(label))}</span><b>{value_html}</b><small>{html.escape(str(detail))}</small></div>')
    page='''<!doctype html><html><head><meta charset="utf-8"><style>
    *{box-sizing:border-box}body{margin:0;background:transparent;font-family:Arial,sans-serif;color:white}
    .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:11px;padding:2px}
    .k{position:relative;overflow:hidden;min-height:95px;padding:13px 15px;border-radius:14px;background:linear-gradient(145deg,#192744,#0d172b);border:1px solid rgba(167,139,250,.3);border-top:2px solid #f6c85f;box-shadow:0 9px 22px #0003;animation:rise .55s ease-out both}
    .k span.label{display:block;color:#aabbd4;font-size:11px;text-transform:uppercase;letter-spacing:1px;font-weight:bold}.k b{display:block;margin:7px 0 2px;color:#fff;font-size:25px;letter-spacing:-.5px}.k small{color:#d4c7ff;font-size:11px}
    @keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
    @media(prefers-reduced-motion:reduce){*{animation:none!important}}
    </style></head><body><div class="kpis">'''+''.join(cards)+'''</div><script>
    const nodes=[...document.querySelectorAll('.count')];
    nodes.forEach((el,i)=>{const target=Number(el.dataset.target),d=Number(el.dataset.decimals),start=performance.now()+i*90,duration=1150;
    function tick(now){const p=Math.min(1,Math.max(0,(now-start)/duration));const eased=1-Math.pow(1-p,3);const v=target*eased;el.textContent=v.toLocaleString('fr-FR',{minimumFractionDigits:d,maximumFractionDigits:d});if(p<1)requestAnimationFrame(tick)}
    if(window.matchMedia('(prefers-reduced-motion: reduce)').matches)el.textContent=target.toLocaleString('fr-FR',{minimumFractionDigits:d,maximumFractionDigits:d});else requestAnimationFrame(tick);
    });</script></body></html>'''
    components.html(page,height=115,scrolling=False)

def chart(fig,h=340):
    fig.update_layout(template='plotly_dark',height=h,paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
        transition_duration=650,margin=dict(l=10,r=10,t=42,b=12),font_family='Barlow',font_color='#dce7f8',
        colorway=[CYAN,VIOLET,SAND,TEAL,CORAL],title_font=dict(family='Space Grotesk',size=17,color='#f3eaff'))
    fig.update_xaxes(gridcolor='rgba(167,139,250,.12)',zerolinecolor='rgba(167,139,250,.18)')
    fig.update_yaxes(gridcolor='rgba(167,139,250,.12)',zerolinecolor='rgba(167,139,250,.18)')
    st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})
