"""ReMap Design System — shared visual language for every ReMap screen.

ReMap's mascot is a chunky rounded block with a heavy ink outline, a flat
body colour and a darker bottom edge.  The whole interface is built from that
same vocabulary so the character never looks pasted onto a web page:

    * heavy ink outlines (never hairlines)
    * flat colour + a darker bottom band instead of soft gradients
    * hard offset shadows that make controls look physically pressable
    * a bright outdoor palette - sky, grass, water, sand, wood, sunshine

Everything here is plain CSS/SVG text that `main.py` inlines into its HTML
documents.  Nothing is fetched from a CDN and no new runtime asset is
introduced, so the server keeps working on a school intranet and inside the
Windows portable build exactly as before.

Sections
--------
``TOKENS_CSS``       colour / radius / border / shadow / typography variables
``ANIMATIONS_CSS``   every @keyframes used by the design system
``BASE_CSS``         reset, typography, the living world background
``COMPONENTS_CSS``   buttons, inputs, panels, badges, HUD, modal, toast …
``ICON_SPRITE``      the inline SVG icon set (no emoji anywhere in the UI)
``WORLD_BACKDROP``   markup for the animated sky / hills / grass backdrop
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# 1. Design tokens
# ---------------------------------------------------------------------------

TOKENS_CSS = """
:root{
  /* ---- world palette -------------------------------------------------- */
  --rm-sky-top:#49bdf0;
  --rm-sky-mid:#8fdcff;
  --rm-sky-low:#d9f3ff;
  --rm-hill-far:#8ed173;
  --rm-hill-near:#6fbc4e;
  --rm-grass:#7cc44a;
  --rm-grass-light:#a4de6b;
  --rm-grass-dark:#4f9630;
  --rm-grass-deep:#3a7623;
  --rm-water:#49c7e8;
  --rm-water-dark:#2794b8;
  --rm-sand:#f7dfa6;
  --rm-sand-dark:#d7ad62;
  --rm-wood:#c8874d;
  --rm-wood-dark:#8d5526;
  --rm-wood-deep:#6b3d18;

  /* ---- brand roles ---------------------------------------------------- */
  /* Primary  = sunshine yellow, the "do it" colour (game start, confirm)   */
  --rm-primary:#ffc63c;
  --rm-primary-light:#ffe08a;
  --rm-primary-dark:#e2920a;
  /* Secondary = leaf green, the "ready / ok" colour                       */
  --rm-secondary:#5fcc4b;
  --rm-secondary-light:#95e887;
  --rm-secondary-dark:#2f8f2a;
  /* Accent   = tomato red, the "careful / battle" colour                  */
  --rm-accent:#ff6a4d;
  --rm-accent-light:#ffa38e;
  --rm-accent-dark:#d13d22;
  /* Support  = sky blue, used for information and the map frame           */
  --rm-support:#3eaef0;
  --rm-support-light:#93d8ff;
  --rm-support-dark:#1b6fa8;

  /* ---- surfaces ------------------------------------------------------- */
  --rm-cream:#fffaf0;
  --rm-paper:#fff4de;
  --rm-paper-edge:#f0dcb4;
  --rm-board:#fffdf7;
  --rm-shade:#f3e6cb;

  /* ---- ink & text ----------------------------------------------------- */
  --rm-ink:#1e2a38;
  --rm-ink-soft:#44566e;
  --rm-ink-faint:#7b8ca3;
  --rm-text:#23313f;
  --rm-text-mute:#5e7186;
  --rm-on-dark:#fffaf0;

  /* ---- team colours (fixed by the game rules) -------------------------- */
  --rm-team-a:#3f8fe0;
  --rm-team-b:#e8513f;
  --rm-team-c:#ffd341;
  --rm-team-d:#2f9e4f;
  --rm-team-e:#9aa6b4;

  /* ---- outlines ------------------------------------------------------- */
  --rm-bw:3px;
  --rm-bw-s:2px;
  --rm-bw-l:4px;
  --rm-line:var(--rm-bw) solid var(--rm-ink);
  --rm-line-s:var(--rm-bw-s) solid var(--rm-ink);

  /* ---- radii: deliberately different per component family -------------- */
  --rm-r-chip:999px;
  --rm-r-input:11px;
  --rm-r-btn:15px;
  --rm-r-tile:13px;
  --rm-r-panel:20px;
  --rm-r-board:26px;
  --rm-r-stage:32px;

  /* ---- hard toy shadows ------------------------------------------------ */
  --rm-drop:0 4px 0 rgba(30,42,56,.26), 0 9px 18px rgba(30,42,56,.17);
  --rm-drop-lg:0 6px 0 rgba(30,42,56,.24), 0 16px 30px rgba(30,42,56,.20);
  --rm-drop-sm:0 3px 0 rgba(30,42,56,.22), 0 6px 12px rgba(30,42,56,.14);
  --rm-inset:inset 0 3px 0 rgba(255,255,255,.62), inset 0 -4px 0 rgba(30,42,56,.14);
  --rm-inset-deep:inset 0 3px 7px rgba(30,42,56,.20);

  /* ---- type ------------------------------------------------------------ */
  --rm-font:'Pretendard','Pretendard Variable','Noto Sans KR','Apple SD Gothic Neo',
            'Malgun Gothic','맑은 고딕','NanumSquareRound','Nanum Gothic',system-ui,
            'Segoe UI',sans-serif;
  --rm-fs-micro:11px;
  --rm-fs-mini:12.5px;
  --rm-fs-body:14.5px;
  --rm-fs-lead:16px;
  --rm-fs-title:clamp(22px,3.1vw,30px);
  --rm-fs-hero:clamp(30px,5.4vw,52px);

  /* ---- motion ---------------------------------------------------------- */
  --rm-ease-pop:cubic-bezier(.18,.89,.32,1.28);
  --rm-ease-out:cubic-bezier(.22,.61,.36,1);
  --rm-t-fast:.12s;
  --rm-t:.18s;

  /* ---- map viewport scale (driven by the zoom buttons) ------------------ */
  --student-map-scale:1;
  --teacher-map-scale:1;
}
"""


# ---------------------------------------------------------------------------
# 2. Animation library
# ---------------------------------------------------------------------------

ANIMATIONS_CSS = """
/* --- backdrop life -------------------------------------------------------- */
@keyframes rmCloudDrift{from{transform:translate3d(-28vw,0,0)}to{transform:translate3d(128vw,0,0)}}
@keyframes rmCloudBob{0%,100%{transform:translate3d(0,0,0)}50%{transform:translate3d(0,-7px,0)}}
@keyframes rmSway{0%,100%{transform:rotate(-2.4deg)}50%{transform:rotate(2.4deg)}}
@keyframes rmSwaySoft{0%,100%{transform:rotate(-1.2deg)}50%{transform:rotate(1.2deg)}}
@keyframes rmFlagWave{0%,100%{transform:skewY(-3deg) scaleX(1)}50%{transform:skewY(3deg) scaleX(.94)}}
@keyframes rmTwinkle{0%,100%{opacity:.15;transform:scale(.7)}50%{opacity:.85;transform:scale(1.15)}}
@keyframes rmFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}
@keyframes rmWave{0%{transform:translateX(0)}100%{transform:translateX(-64px)}}
@keyframes rmSpin{to{transform:rotate(360deg)}}

/* --- entrances ------------------------------------------------------------ */
@keyframes rmRise{from{opacity:0;transform:translate3d(0,16px,0) scale(.965)}
                  to{opacity:1;transform:translate3d(0,0,0) scale(1)}}
@keyframes rmPop{0%{opacity:0;transform:scale(.86)}62%{opacity:1;transform:scale(1.035)}100%{transform:scale(1)}}
@keyframes rmDropIn{0%{opacity:0;transform:translate3d(0,-22px,0) scale(.94)}
                    65%{opacity:1;transform:translate3d(0,4px,0) scale(1.015)}
                    100%{transform:translate3d(0,0,0) scale(1)}}
@keyframes rmPopSpot{0%{opacity:0;transform:scale(.4) translateY(10px)}
                     55%{opacity:1;transform:scale(1.12) translateY(-3px)}
                     100%{transform:scale(1) translateY(0)}}

/* --- arrivals ------------------------------------------------------------- */
@keyframes rmLand{0%{transform:translateY(-14px) scaleY(1.12) scaleX(.9)}
                  55%{transform:translateY(0) scaleY(.82) scaleX(1.16)}
                  78%{transform:translateY(-3px) scaleY(1.06) scaleX(.97)}
                  100%{transform:translateY(0) scale(1)}}
@keyframes rmPuff{0%{opacity:0;transform:scale(.4)}35%{opacity:.95;transform:scale(1)}
                  100%{opacity:0;transform:scale(1.5)}}
@keyframes rmSparkRing{0%{opacity:.9;transform:scale(.35)}100%{opacity:0;transform:scale(1.5)}}
@keyframes rmBurst{0%{opacity:0;transform:translate(0,0) scale(.6) rotate(0)}
                   18%{opacity:1}
                   100%{opacity:0;transform:translate(var(--bx,0),var(--by,-90px)) scale(1) rotate(var(--br,220deg))}}
@keyframes rmRing{0%{opacity:.85;transform:translate(-50%,-50%) scale(.3)}
                  100%{opacity:0;transform:translate(-50%,-50%) scale(1.45)}}

/* --- feedback ------------------------------------------------------------- */
@keyframes rmNudge{0%,100%{transform:translateY(0)}45%{transform:translateY(-4px)}}
@keyframes rmCountPop{0%{opacity:0;transform:scale(.45) rotate(-6deg)}
                      45%{opacity:1;transform:scale(1.16) rotate(2deg)}
                      100%{opacity:1;transform:scale(1) rotate(0)}}
@keyframes rmShake{0%,100%{transform:translateX(0)}
                   18%{transform:translateX(-7px)}38%{transform:translateX(7px)}
                   58%{transform:translateX(-4px)}78%{transform:translateX(3px)}}
@keyframes rmGoodBounce{0%{transform:scale(1)}38%{transform:scale(1.045)}70%{transform:scale(.99)}100%{transform:scale(1)}}
@keyframes rmShine{0%{transform:translateX(-120%) skewX(-18deg)}100%{transform:translateX(320%) skewX(-18deg)}}
@keyframes rmNumberPop{0%{transform:scale(1)}35%{transform:scale(1.26)}100%{transform:scale(1)}}
@keyframes rmFlash{0%,100%{opacity:0}40%{opacity:1}}

/* --- battle --------------------------------------------------------------- */
@keyframes rmSlamLeft{0%{opacity:0;transform:translate3d(-56%,0,0) rotate(-7deg)}
                      58%{opacity:1;transform:translate3d(5%,0,0) rotate(2deg)}
                      100%{transform:translate3d(0,0,0) rotate(0)}}
@keyframes rmSlamRight{0%{opacity:0;transform:translate3d(56%,0,0) rotate(7deg)}
                       58%{opacity:1;transform:translate3d(-5%,0,0) rotate(-2deg)}
                       100%{transform:translate3d(0,0,0) rotate(0)}}
@keyframes rmVsStamp{0%{opacity:0;transform:scale(2.3) rotate(-16deg)}
                     55%{opacity:1;transform:scale(.9) rotate(4deg)}
                     78%{transform:scale(1.08) rotate(-2deg)}
                     100%{opacity:1;transform:scale(1) rotate(-4deg)}}
@keyframes rmRayTurn{to{transform:rotate(360deg)}}

/* --- the curtain between the game and the stage --------------------------- */
@keyframes rmCurtainTop{0%{transform:translateY(-102%)}
                        34%{transform:translateY(0)}
                        62%{transform:translateY(0)}
                        100%{transform:translateY(-102%)}}
@keyframes rmCurtainBottom{0%{transform:translateY(102%)}
                           34%{transform:translateY(0)}
                           62%{transform:translateY(0)}
                           100%{transform:translateY(102%)}}
@keyframes rmStamp{0%{opacity:0;transform:translate(-50%,-50%) scale(2.4) rotate(-10deg)}
                   36%{opacity:0;transform:translate(-50%,-50%) scale(1.5) rotate(-6deg)}
                   48%{opacity:1;transform:translate(-50%,-50%) scale(.94) rotate(2deg)}
                   58%{transform:translate(-50%,-50%) scale(1.04) rotate(-1deg)}
                   70%{opacity:1;transform:translate(-50%,-50%) scale(1) rotate(0)}
                   100%{opacity:0;transform:translate(-50%,-50%) scale(1.1) rotate(0)}}

/* --- ceremony ------------------------------------------------------------- */
@keyframes rmCrownFloat{0%,100%{transform:translate(-50%,0) rotate(-7deg)}
                        50%{transform:translate(-50%,-6px) rotate(6deg)}}
@keyframes rmConfetti{0%{opacity:0;transform:translate3d(0,-18px,0) rotate(0)}
                      12%{opacity:1}
                      100%{opacity:0;transform:translate3d(var(--cx,14px),150px,0) rotate(var(--cr,320deg))}}
@keyframes rmSpotlight{0%,100%{opacity:.42;transform:translateX(-50%) scaleY(1)}
                       50%{opacity:.68;transform:translateX(-50%) scaleY(1.05)}}
@keyframes rmGlowPulse{0%,100%{opacity:.45;transform:translate(-50%,-50%) scale(.94)}
                       50%{opacity:.8;transform:translate(-50%,-50%) scale(1.06)}}

/* Respect the OS "reduce motion" switch: keep the game readable, drop the
   decorative looping movement. */
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{
    animation-duration:.01ms!important;animation-iteration-count:1!important;
    transition-duration:.01ms!important;scroll-behavior:auto!important;
  }
}
"""


# ---------------------------------------------------------------------------
# 3. Base layer: reset, typography, living world backdrop
# ---------------------------------------------------------------------------

BASE_CSS = """
*,*::before,*::after{box-sizing:border-box}
[hidden]{display:none!important}
html,body{margin:0;padding:0;min-height:100%}
html{-webkit-text-size-adjust:100%;background:var(--rm-sky-low)}
body{
  font-family:var(--rm-font);
  font-size:var(--rm-fs-body);
  font-weight:700;
  color:var(--rm-text);
  background:transparent;
  overflow-x:hidden;
  -webkit-tap-highlight-color:transparent;
}
img{max-width:100%}
h1,h2,h3,h4{margin:0;font-weight:900;letter-spacing:-.5px;line-height:1.18}
p{margin:0}
b,strong{font-weight:900}
a{color:var(--rm-support-dark)}

/* ---- sticker lettering for game titles ---------------------------------- */
.rmInk{
  color:var(--rm-cream);
  text-shadow:
    -2px 0 var(--rm-ink),2px 0 var(--rm-ink),0 -2px var(--rm-ink),0 2px var(--rm-ink),
    -2px -2px var(--rm-ink),2px -2px var(--rm-ink),-2px 2px var(--rm-ink),2px 2px var(--rm-ink),
    0 5px 0 rgba(30,42,56,.30);
}
.rmInk.sun{color:var(--rm-primary)}
.rmInk.leaf{color:var(--rm-secondary-light)}

/* ---- the living ReMap world --------------------------------------------- */
.rmWorld{position:fixed;inset:0;z-index:-1;pointer-events:none;overflow:hidden;
         background:linear-gradient(180deg,var(--rm-sky-top) 0%,var(--rm-sky-mid) 42%,var(--rm-sky-low) 72%)}
.rmWorld .sun{position:absolute;top:-70px;right:-70px;width:280px;height:280px;border-radius:50%;
  background:radial-gradient(circle,rgba(255,232,150,.95) 0%,rgba(255,220,120,.55) 42%,rgba(255,220,120,0) 70%);
  animation:rmFloat 9s ease-in-out infinite}
.rmWorld .cloud{position:absolute;opacity:.92;will-change:transform}
.rmWorld .cloud i{display:block;position:relative;width:var(--w,120px);height:calc(var(--w,120px)*.34);
  background:#fff;border-radius:999px;box-shadow:0 6px 0 rgba(120,180,215,.22)}
.rmWorld .cloud i::before,.rmWorld .cloud i::after{content:"";position:absolute;background:#fff;border-radius:50%}
.rmWorld .cloud i::before{width:52%;height:118%;left:12%;top:-62%}
.rmWorld .cloud i::after{width:38%;height:92%;right:14%;top:-44%}
.rmWorld .c1{top:7%;--w:132px;animation:rmCloudDrift 92s linear infinite}
.rmWorld .c2{top:17%;--w:88px;opacity:.78;animation:rmCloudDrift 128s linear infinite -30s}
.rmWorld .c3{top:30%;--w:168px;opacity:.6;animation:rmCloudDrift 160s linear infinite -80s}
.rmWorld .c4{top:4%;--w:74px;opacity:.66;animation:rmCloudDrift 112s linear infinite -62s}
.rmWorld .c5{top:24%;--w:108px;opacity:.5;animation:rmCloudDrift 146s linear infinite -110s}
.rmWorld .hills{position:absolute;left:0;right:0;bottom:168px;width:100%;height:190px;display:block}
.rmWorld .ground{position:absolute;left:0;right:0;bottom:0;height:176px;
  background:linear-gradient(180deg,var(--rm-grass-light) 0,var(--rm-grass) 28%,var(--rm-grass-dark) 100%);
  border-top:var(--rm-bw-l) solid var(--rm-grass-deep)}
.rmWorld .ground::before{content:"";position:absolute;inset:0;opacity:.34;
  background:repeating-linear-gradient(104deg,rgba(255,255,255,.26) 0 9px,rgba(255,255,255,0) 9px 26px)}
.rmWorld .fence{position:absolute;left:0;right:0;bottom:118px;height:54px;opacity:.95}
.rmWorld .tree{position:absolute;bottom:120px;transform-origin:50% 100%;animation:rmSway 5.4s ease-in-out infinite}
.rmWorld .tree.t2{animation-duration:6.8s;animation-delay:-1.4s}
.rmWorld .tree.t3{animation-duration:4.6s;animation-delay:-2.6s}
.rmWorld .tree.t4{animation-duration:7.6s;animation-delay:-3.4s}
.rmWorld .tuft{position:absolute;bottom:92px;transform-origin:50% 100%;animation:rmSwaySoft 3.8s ease-in-out infinite}
.rmWorld .spark{position:absolute;width:9px;height:9px;border-radius:50%;background:#fff6c9;
  box-shadow:0 0 9px 3px rgba(255,239,170,.62);animation:rmTwinkle 4.2s ease-in-out infinite}
.rmWorld::after{content:"";position:absolute;inset:0;
  background:radial-gradient(ellipse at 50% 108%,rgba(30,42,56,.20),transparent 58%)}

/* A dimmer, calmer backdrop while a game is actually being played. */
body.remap-game-active .rmWorld{filter:saturate(.92) brightness(.97)}

/* The backdrop sits one layer behind the page inside body's own stacking
   context.  Nothing else is repositioned, so fixed overlays stay fixed and
   keep the z-index they ask for (toast 70, modals 60, battle 55, ...). */
body{position:relative;z-index:0}

/* ---- scrollbars shaped like the rest of the world ------------------------ */
*{scrollbar-width:thin;scrollbar-color:var(--rm-wood) rgba(255,255,255,.35)}
*::-webkit-scrollbar{width:11px;height:11px}
*::-webkit-scrollbar-track{background:rgba(30,42,56,.07);border-radius:999px}
*::-webkit-scrollbar-thumb{background:var(--rm-wood);border:2px solid rgba(255,255,255,.5);border-radius:999px}
*::-webkit-scrollbar-thumb:hover{background:var(--rm-wood-dark)}

/* ---- icon system --------------------------------------------------------- */
.rmIconDefs{position:absolute;width:0;height:0;overflow:hidden}
.ic{width:1.05em;height:1.05em;flex:none;display:inline-block;vertical-align:-.16em;
    fill:none;stroke:currentColor;stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}
.ic.fill{fill:currentColor;stroke:none}
.ic.lg{width:1.5em;height:1.5em}
.ic.xl{width:2.1em;height:2.1em}
"""


# ---------------------------------------------------------------------------
# 4. Reusable components
# ---------------------------------------------------------------------------

COMPONENTS_CSS = """
/* =========================================================================
   BUTTONS — physical toy buttons: flat top light, darker bottom band,
   heavy ink outline and a hard shadow that collapses when pressed.
   ====================================================================== */
button,.rmBtn{
  position:relative;
  display:inline-flex;align-items:center;justify-content:center;gap:8px;
  min-height:46px;padding:11px 20px;
  font-family:var(--rm-font);font-size:var(--rm-fs-body);font-weight:900;letter-spacing:-.3px;
  color:var(--rm-ink);
  background:linear-gradient(180deg,var(--rm-primary-light) 0%,var(--rm-primary) 46%,var(--rm-primary-dark) 100%);
  border:var(--rm-line);border-radius:var(--rm-r-btn);
  box-shadow:0 5px 0 rgba(30,42,56,.34),0 10px 16px rgba(30,42,56,.17),var(--rm-inset);
  cursor:pointer;overflow:hidden;
  transition:transform var(--rm-t-fast) var(--rm-ease-out),
             box-shadow var(--rm-t-fast) var(--rm-ease-out),
             filter var(--rm-t-fast) var(--rm-ease-out);
  -webkit-appearance:none;appearance:none;
  touch-action:manipulation;
}
button::after,.rmBtn::after{
  content:"";position:absolute;top:0;bottom:0;left:0;width:38%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.55),transparent);
  transform:translateX(-140%) skewX(-18deg);pointer-events:none;
}
button:hover:not(:disabled),.rmBtn:hover{transform:translateY(-3px) scale(1.012);
  box-shadow:0 8px 0 rgba(30,42,56,.34),0 16px 24px rgba(30,42,56,.20),var(--rm-inset);filter:saturate(1.08)}
button:hover:not(:disabled)::after,.rmBtn:hover::after{animation:rmShine .62s var(--rm-ease-out)}
button:active:not(:disabled),.rmBtn:active{transform:translateY(4px) scale(.985);
  box-shadow:0 1px 0 rgba(30,42,56,.34),0 3px 7px rgba(30,42,56,.18),var(--rm-inset)}
button:focus-visible,.rmBtn:focus-visible,
input:focus-visible,select:focus-visible,textarea:focus-visible{
  outline:3px solid var(--rm-support);outline-offset:3px}
button:disabled{opacity:.52;cursor:not-allowed;transform:none;filter:grayscale(.35)}

/* --- variants: each family has its own silhouette, not just a hue -------- */
button.ghost{                              /* carved wooden sign            */
  background:linear-gradient(180deg,#fffdf6 0%,var(--rm-paper) 52%,var(--rm-paper-edge) 100%);
  color:var(--rm-ink);border-radius:13px}
button.soft{                               /* paper tag, clipped corner     */
  background:linear-gradient(180deg,#eafaff 0%,#cdf0ff 52%,#9ddcf5 100%);
  color:var(--rm-support-dark);border-radius:9px 17px 9px 17px}
button.danger{
  background:linear-gradient(180deg,var(--rm-accent-light) 0%,var(--rm-accent) 46%,var(--rm-accent-dark) 100%);
  color:#fff6f2;text-shadow:0 1px 0 rgba(30,42,56,.42)}
button.go{                                 /* big leafy confirm             */
  background:linear-gradient(180deg,var(--rm-secondary-light) 0%,var(--rm-secondary) 46%,var(--rm-secondary-dark) 100%);
  color:#0f2d12}
button.flat{box-shadow:var(--rm-drop-sm);min-height:38px;padding:7px 13px;border-width:var(--rm-bw-s)}

/* The one true call-to-action: wider, taller, with a sunny halo. */
.rmCta{
  min-height:62px;padding:14px 38px;font-size:clamp(17px,2.3vw,22px);border-width:var(--rm-bw-l);
  border-radius:19px;letter-spacing:-.6px;
  background:linear-gradient(180deg,#ffe9a3 0%,var(--rm-primary) 44%,var(--rm-primary-dark) 100%);
  box-shadow:0 7px 0 rgba(30,42,56,.36),0 18px 30px rgba(226,146,10,.34),var(--rm-inset);
}
.rmCta:hover:not(:disabled){box-shadow:0 11px 0 rgba(30,42,56,.36),0 26px 40px rgba(226,146,10,.40),var(--rm-inset)}
.rmCta:active:not(:disabled){box-shadow:0 2px 0 rgba(30,42,56,.36),0 6px 12px rgba(226,146,10,.30),var(--rm-inset)}

/* =========================================================================
   FORM CONTROLS — recessed paper slots, clearly "write here"
   ====================================================================== */
input,textarea,select{
  width:100%;min-height:46px;padding:11px 14px;
  font-family:var(--rm-font);font-size:var(--rm-fs-body);font-weight:800;color:var(--rm-text);
  background:linear-gradient(180deg,#fdf6e6 0%,var(--rm-cream) 38%,#fffdf8 100%);
  border:var(--rm-line);border-radius:var(--rm-r-input);
  box-shadow:var(--rm-inset-deep);
  transition:border-color var(--rm-t),box-shadow var(--rm-t),transform var(--rm-t-fast);
  -webkit-appearance:none;appearance:none;
}
textarea{min-height:66px;line-height:1.5;resize:vertical}
input::placeholder,textarea::placeholder{color:var(--rm-ink-faint);font-weight:700}
input:focus,textarea:focus,select:focus{outline:none;border-color:var(--rm-support-dark);
  box-shadow:var(--rm-inset-deep),0 0 0 4px rgba(62,174,240,.28);transform:translateY(-1px)}
input[type=number]{text-align:center;letter-spacing:.3px}
input[type=file]{padding:8px 10px;font-weight:800;box-shadow:none;background:var(--rm-paper)}
input[type=file]::file-selector-button{
  margin-right:10px;padding:7px 13px;font-family:var(--rm-font);font-weight:900;color:var(--rm-ink);
  background:linear-gradient(180deg,#fff,var(--rm-paper-edge));border:var(--rm-line-s);border-radius:9px;cursor:pointer}
select{background-image:
    linear-gradient(45deg,transparent 50%,var(--rm-ink) 50%),
    linear-gradient(135deg,var(--rm-ink) 50%,transparent 50%);
  background-position:calc(100% - 20px) 50%,calc(100% - 14px) 50%;
  background-size:6px 6px,6px 6px;background-repeat:no-repeat;padding-right:38px}
input[type=range]{min-height:0;height:26px;padding:0;background:none;border:0;box-shadow:none;cursor:pointer}
input[type=range]::-webkit-slider-runnable-track{height:12px;border:var(--rm-line-s);border-radius:999px;
  background:linear-gradient(180deg,#e7f6ff,#bfe6ff)}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:22px;height:22px;margin-top:-7px;
  border:var(--rm-line-s);border-radius:50%;
  background:linear-gradient(180deg,var(--rm-primary-light),var(--rm-primary-dark));
  box-shadow:0 2px 0 rgba(30,42,56,.3)}
input[type=range]::-moz-range-track{height:12px;border:var(--rm-line-s);border-radius:999px;background:#cfeaff}
input[type=range]::-moz-range-thumb{width:20px;height:20px;border:var(--rm-line-s);border-radius:50%;
  background:var(--rm-primary)}
input[type=checkbox],input[type=radio]{
  width:21px;height:21px;min-height:0;padding:0;flex:none;cursor:pointer;
  border:var(--rm-line-s);box-shadow:none;background:var(--rm-cream);display:inline-grid;place-content:center}
input[type=radio]{border-radius:50%}
input[type=checkbox]{border-radius:6px}
input[type=checkbox]::before,input[type=radio]::before{
  content:"";width:11px;height:11px;transform:scale(0);transition:transform var(--rm-t) var(--rm-ease-pop);
  background:var(--rm-secondary-dark);border-radius:3px}
input[type=radio]::before{border-radius:50%}
input[type=checkbox]:checked,input[type=radio]:checked{background:var(--rm-secondary-light);border-color:var(--rm-ink)}
input[type=checkbox]:checked::before,input[type=radio]:checked::before{transform:scale(1)}
label{font-weight:900;color:var(--rm-ink-soft);font-size:var(--rm-fs-mini)}

/* =========================================================================
   SURFACES — boards pinned into the world, each with a stitched edge
   ====================================================================== */
.panel{
  position:relative;
  background:linear-gradient(180deg,var(--rm-board) 0%,var(--rm-cream) 62%,var(--rm-paper) 100%);
  border:var(--rm-line);border-radius:var(--rm-r-panel);
  box-shadow:var(--rm-drop);
  padding:14px 15px;
}
.panel>h3,.panel>.sectionTitle{
  display:flex;align-items:center;gap:7px;margin:-4px -3px 11px;padding:0 0 9px;
  font-size:15px;font-weight:900;color:var(--rm-ink);
  border-bottom:var(--rm-bw-s) dashed rgba(30,42,56,.26);
}
.panel>h3::before,.panel>.sectionTitle::before{
  content:"";width:11px;height:11px;flex:none;border:var(--rm-bw-s) solid var(--rm-ink);border-radius:4px;
  background:var(--rm-primary);box-shadow:1px 2px 0 rgba(30,42,56,.25)}
.card{
  position:relative;
  background:linear-gradient(180deg,#fffdf8 0%,var(--rm-cream) 55%,var(--rm-paper) 100%);
  border:var(--rm-bw-l) solid var(--rm-ink);border-radius:var(--rm-r-board);
  box-shadow:var(--rm-drop-lg);
  padding:22px;
  animation:rmRise .34s var(--rm-ease-out) both;
}
/* a small wooden caption tab that can be dropped on any board */
.rmTab{
  display:inline-flex;align-items:center;gap:7px;
  padding:6px 14px;border:var(--rm-line-s);border-radius:11px 11px 0 0;border-bottom:0;
  background:linear-gradient(180deg,var(--rm-wood),var(--rm-wood-dark));
  color:#fff7ec;font-weight:900;font-size:var(--rm-fs-mini);
  text-shadow:0 1px 0 rgba(30,42,56,.45);
}

/* =========================================================================
   SMALL PARTS — chips, badges, stat rows, list rows
   ====================================================================== */
.mini{font-size:var(--rm-fs-mini);font-weight:800;color:var(--rm-text-mute);line-height:1.45}
.badge,.teamPill{
  display:inline-flex;align-items:center;gap:5px;padding:4px 11px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,var(--rm-primary-light),var(--rm-primary));
  color:var(--rm-ink);font-size:var(--rm-fs-micro);font-weight:900;
  box-shadow:0 2px 0 rgba(30,42,56,.26)}
.teamPill{background:linear-gradient(180deg,var(--rm-support-light),var(--rm-support));color:#0a2f48;
  white-space:nowrap}
.statusBadge{
  display:inline-flex;align-items:center;gap:6px;padding:7px 14px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper-edge));
  color:var(--rm-ink);font-size:var(--rm-fs-mini);font-weight:900;white-space:nowrap;
  box-shadow:0 3px 0 rgba(30,42,56,.26)}
.statusBadge::before{content:"";width:9px;height:9px;border-radius:50%;flex:none;
  border:2px solid var(--rm-ink);background:var(--rm-ink-faint)}
.statusBadge.status-waiting::before{background:var(--rm-primary)}
.statusBadge.status-running::before{background:var(--rm-secondary);
  box-shadow:0 0 0 0 rgba(95,204,75,.8);animation:rmTwinkle 1.6s ease-in-out infinite}
.statusBadge.status-finished::before{background:var(--rm-accent)}

/* rank / log / battle rows share one stitched-row look */
.rankItem,.logItem,.battleItem,.item,.treasureSummaryItem,.diagItem{
  display:flex;align-items:center;justify-content:space-between;gap:9px;
  padding:8px 11px;margin-bottom:6px;
  background:linear-gradient(180deg,#fffdf7,var(--rm-paper));
  border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  box-shadow:0 2px 0 rgba(30,42,56,.17);
  font-size:var(--rm-fs-mini);font-weight:800;color:var(--rm-text);
}
.rankItem strong,.battleItem strong,.item strong,.treasureSummaryItem strong{
  color:var(--rm-ink);font-size:15px;font-weight:900;flex:none}
.rankItem:nth-child(1){background:linear-gradient(180deg,#fff3c4,#ffe28a);border-color:var(--rm-ink)}
.rankItem:nth-child(2){background:linear-gradient(180deg,#fbfdff,#e3edf6)}
.rankItem:nth-child(3){background:linear-gradient(180deg,#fff4e8,#ffe2c6)}
.logItem{font-size:var(--rm-fs-micro);color:var(--rm-text-mute);gap:8px}
.logItem span:first-child{flex:none;font-weight:900;color:var(--rm-support-dark)}
.logItem span:last-child{text-align:right}

/* numeric read-outs that must be instantly legible across a classroom */
.rmStat{
  display:flex;flex-direction:column;gap:2px;padding:9px 12px;
  border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#fffdf7,var(--rm-paper));
  box-shadow:0 3px 0 rgba(30,42,56,.2)}
.rmStat>span{font-size:var(--rm-fs-micro);font-weight:900;color:var(--rm-text-mute);letter-spacing:-.2px}
.rmStat>strong{font-size:21px;font-weight:900;color:var(--rm-ink);line-height:1.1;
  font-variant-numeric:tabular-nums}
.rmStat.pop>strong{animation:rmNumberPop .34s var(--rm-ease-pop)}
.rmStat.hi{background:linear-gradient(180deg,#fff0bb,var(--rm-primary));border-color:var(--rm-ink)}

/* =========================================================================
   TOP BAR — a hanging wooden signboard
   ====================================================================== */
.topbar{
  position:sticky;top:0;z-index:30;
  display:flex;align-items:center;gap:12px;
  height:62px;padding:0 16px;
  background:linear-gradient(180deg,var(--rm-wood) 0%,#b1703a 55%,var(--rm-wood-dark) 100%);
  border-bottom:var(--rm-bw-l) solid var(--rm-wood-deep);
  box-shadow:0 6px 0 rgba(107,61,24,.35),0 14px 26px rgba(30,42,56,.26);
}
.topbar::after{content:"";position:absolute;left:0;right:0;bottom:-4px;height:4px;
  background:repeating-linear-gradient(90deg,rgba(255,255,255,.22) 0 12px,transparent 12px 26px)}
.brand{
  display:inline-flex;align-items:center;gap:8px;flex:none;
  font-size:21px;font-weight:900;letter-spacing:-1px;color:var(--rm-cream);
  text-shadow:0 2px 0 rgba(30,42,56,.55)}
.brand .ic{width:27px;height:27px}
.roomTitle{
  flex:1;min-width:0;text-align:center;
  font-size:clamp(16px,2.4vw,23px);font-weight:900;letter-spacing:-.8px;color:var(--rm-primary);
  text-shadow:-2px 0 var(--rm-wood-deep),2px 0 var(--rm-wood-deep),0 -2px var(--rm-wood-deep),
              0 2px var(--rm-wood-deep),0 4px 0 rgba(30,42,56,.35);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.topActions{display:flex;align-items:center;gap:9px;flex:none}

/* =========================================================================
   OVERLAYS — modal, toast, countdown
   ====================================================================== */
.rmScrim{position:fixed;inset:0;background:rgba(16,28,42,.62);z-index:50}
.settingsModal,.qrModal{
  position:fixed;inset:0;z-index:60;display:none;align-items:center;justify-content:center;padding:18px;
  background:radial-gradient(circle at 50% 38%,rgba(62,174,240,.26),transparent 56%),rgba(16,28,42,.66)}
.settingsModal.show,.qrModal.show{display:flex}
.settingsCard,.qrModalCard{
  position:relative;width:min(960px,96vw);max-height:92vh;overflow:auto;
  background:linear-gradient(180deg,#fffdf8,var(--rm-cream) 55%,var(--rm-paper));
  border:var(--rm-bw-l) solid var(--rm-ink);border-radius:var(--rm-r-stage);
  box-shadow:0 14px 0 rgba(30,42,56,.26),0 34px 64px rgba(16,28,42,.44);
  padding:24px;animation:rmDropIn .3s var(--rm-ease-pop) both}
.qrModalCard{width:min(560px,94vw);text-align:center}
.settingsClose,.qrModalClose{
  position:absolute;top:13px;right:13px;width:42px;height:42px;min-height:42px;padding:0;
  border-radius:50%;font-size:19px;
  background:linear-gradient(180deg,var(--rm-accent-light),var(--rm-accent-dark));color:#fff}

#toast{
  position:fixed;left:50%;z-index:70;display:none;max-width:min(560px,90vw);
  padding:12px 20px;border:var(--rm-line);border-radius:var(--rm-r-btn);
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper-edge));
  color:var(--rm-ink);font-weight:900;text-align:center;
  box-shadow:0 5px 0 rgba(30,42,56,.3),0 16px 30px rgba(30,42,56,.3);
  pointer-events:none;animation:rmDropIn .26s var(--rm-ease-pop)}
#toast.bottom{bottom:22px;transform:translateX(-50%)}
#toast.center{top:50%;transform:translate(-50%,-50%);font-size:clamp(22px,4.6vw,34px);padding:20px 32px}
#toast.feedback{top:15%;transform:translateX(-50%);font-size:clamp(22px,5vw,36px);padding:18px 34px;min-width:230px}
#toast.success{background:linear-gradient(180deg,var(--rm-secondary-light),var(--rm-secondary));color:#10300f}
#toast.error{background:linear-gradient(180deg,var(--rm-accent-light),var(--rm-accent));color:#fff6f2}

#countdownOverlay{
  position:fixed;inset:0;z-index:58;display:none;align-items:center;justify-content:center;
  pointer-events:none}
/* The number animates its transform, which Chromium promotes to its own
   compositing layer; an unpromoted translucent backdrop then stops painting
   under that layer and a bright rectangle appears around the digit.  Giving
   the dim its own layer too makes the compositor stack them correctly. */
#countdownOverlay::before{
  content:"";position:absolute;inset:0;transform:translateZ(0);
  background:radial-gradient(circle at 50% 46%,rgba(255,255,255,.34),transparent 46%),rgba(16,28,42,.44)}
/* two rings pulse out from behind the number, like a starting signal */
.countRing{position:absolute;left:50%;top:50%;width:min(44vw,380px);height:min(44vw,380px);
  border:6px solid rgba(255,255,255,.72);border-radius:50%;pointer-events:none;
  transform:translate(-50%,-50%) scale(.3);animation:rmRing 1.05s ease-out infinite}
.countRing:last-of-type{animation-delay:.42s;border-color:rgba(255,198,60,.85)}
#countdownText{position:relative;will-change:transform;
  font-size:min(23vw,190px);font-weight:900;letter-spacing:-4px;line-height:1;
  color:var(--rm-primary);
  text-shadow:-5px 0 var(--rm-ink),5px 0 var(--rm-ink),0 -5px var(--rm-ink),0 5px var(--rm-ink),
              -4px -4px var(--rm-ink),4px -4px var(--rm-ink),-4px 4px var(--rm-ink),4px 4px var(--rm-ink),
              0 16px 0 rgba(30,42,56,.34);
  animation:rmCountPop .82s var(--rm-ease-pop)}
#countdownText.start{font-size:min(16vw,132px);color:var(--rm-secondary-light)}

/* =========================================================================
   SHARED MAP FRAME — the window into the game world
   ====================================================================== */
.mapHeader{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px}
.mapTitleWrap h3{margin:0;font-size:16px;color:var(--rm-ink);display:flex;align-items:center;gap:7px}
.mapTitleWrap .mini{margin-top:3px}
#mapWrap,.mapWrap{
  position:relative;display:flex;align-items:center;justify-content:center;
  /* the frame takes the map's own proportions (set from map_width/map_height),
     so there is never a slab of empty board around the play area */
  width:100%;aspect-ratio:var(--map-aspect,1.732);max-height:100%;margin:auto;flex:0 1 auto;min-height:0;
  padding:11px;
  background:linear-gradient(180deg,var(--rm-wood) 0,#a9693a 48%,var(--rm-wood-dark) 100%);
  border:var(--rm-line);border-radius:var(--rm-r-board);
  box-shadow:var(--rm-drop),inset 0 3px 0 rgba(255,255,255,.26),inset 0 -5px 0 rgba(107,61,24,.5);
  overflow:hidden}
#mapWrap::before,.mapWrap::before{
  content:"";position:absolute;inset:5px;border:2px dashed rgba(255,246,228,.34);
  border-radius:19px;pointer-events:none}
canvas{
  position:relative;max-width:100%;max-height:100%;
  border:var(--rm-line);border-radius:17px;background:var(--rm-grass);
  box-shadow:0 8px 0 rgba(107,61,24,.44),0 18px 34px rgba(30,42,56,.32);
  image-rendering:auto}
#gameCanvas{transform:scale(var(--student-map-scale,1));transform-origin:center center;
  transition:transform var(--rm-t) var(--rm-ease-out)}
#teacherCanvas{transform:scale(var(--teacher-map-scale,1));transform-origin:center center;
  transition:transform var(--rm-t) var(--rm-ease-out)}
.mapZoomControls,.teacherMapZoomControls{
  position:absolute;right:14px;bottom:14px;z-index:18;display:none;align-items:center;gap:6px;
  padding:5px 7px;border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper-edge));
  box-shadow:0 3px 0 rgba(30,42,56,.3)}
.mapZoomControls button,.teacherMapZoomControls button{
  width:34px;height:32px;min-height:32px;padding:0;border-radius:9px;font-size:17px;
  box-shadow:0 2px 0 rgba(30,42,56,.3)}
.mapZoomControls span,.teacherMapZoomControls span{
  min-width:46px;text-align:center;font-weight:900;font-size:var(--rm-fs-mini);color:var(--rm-ink)}

/* =========================================================================
   TEAM COLOUR CHIPS (fixed game colours, shared by both roles)
   ====================================================================== */
.teamChip{
  display:inline-flex;align-items:center;gap:6px;padding:5px 12px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  color:#fff;font-weight:900;font-size:var(--rm-fs-micro);
  text-shadow:0 1px 0 rgba(30,42,56,.5);box-shadow:0 3px 0 rgba(30,42,56,.26)}
.teamChip.team-A{background:linear-gradient(180deg,#8ab9ea,var(--rm-team-a))}
.teamChip.team-B{background:linear-gradient(180deg,#f59081,var(--rm-team-b))}
.teamChip.team-C{background:linear-gradient(180deg,#ffe58c,var(--rm-team-c));color:#4a3a00;text-shadow:none}
.teamChip.team-D{background:linear-gradient(180deg,#6fc987,var(--rm-team-d))}
.teamChip.team-E{background:linear-gradient(180deg,#c5cdd6,var(--rm-team-e))}

/* =========================================================================
   EMPTY STATES
   ====================================================================== */
.empty,.emptyPodium{
  padding:20px;text-align:center;font-weight:900;color:var(--rm-text-mute);
  border:var(--rm-bw-s) dashed rgba(30,42,56,.3);border-radius:var(--rm-r-tile);
  background:repeating-linear-gradient(45deg,rgba(255,255,255,.6) 0 11px,rgba(243,230,203,.6) 11px 22px)}
"""


# ---------------------------------------------------------------------------
# 5. Icon set — one consistent stroke style, no emoji anywhere
# ---------------------------------------------------------------------------

ICON_SPRITE = """
<svg class="rmIconDefs" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg">
<defs>
<symbol id="ic-remap" viewBox="0 0 24 24">
  <rect x="2.6" y="2.6" width="18.8" height="18.8" rx="5.2" fill="currentColor" stroke="#1e2a38" stroke-width="2.4"/>
  <rect x="5.9" y="9.4" width="5.1" height="3.6" rx="1.3" fill="#1e2a38" stroke="none"/>
  <rect x="13" y="9.4" width="5.1" height="3.6" rx="1.3" fill="#1e2a38" stroke="none"/>
  <circle cx="7.3" cy="10.7" r="0.95" fill="#fff" stroke="none"/>
  <circle cx="14.4" cy="10.7" r="0.95" fill="#fff" stroke="none"/>
</symbol>
<symbol id="ic-trophy" viewBox="0 0 24 24">
  <path d="M8 3.5h8v5.2a4 4 0 0 1-8 0V3.5Z"/>
  <path d="M8 5.2H5.2a2.6 2.6 0 0 0 2.8 4.2"/><path d="M16 5.2h2.8a2.6 2.6 0 0 1-2.8 4.2"/>
  <path d="M12 12.8V16"/><path d="M9.6 20.5h4.8"/><path d="M10.4 16h3.2v4.5h-3.2z"/>
</symbol>
<symbol id="ic-crown" viewBox="0 0 24 24">
  <path d="M4 18.5h16"/><path d="m4 18.5-1.2-10 5.4 3.8L12 5.4l3.8 6.9 5.4-3.8-1.2 10"/>
</symbol>
<symbol id="ic-medal" viewBox="0 0 24 24">
  <path d="m8.4 2.8 2.4 6.1"/><path d="m15.6 2.8-2.4 6.1"/><circle cx="12" cy="15.2" r="6"/>
  <path d="m12 12.4 1 2 2.2.3-1.6 1.5.4 2.2-2-1-2 1 .4-2.2-1.6-1.5 2.2-.3z"/>
</symbol>
<symbol id="ic-star" viewBox="0 0 24 24">
  <path d="m12 3.2 2.7 5.5 6.1.9-4.4 4.3 1 6-5.4-2.8-5.4 2.8 1-6L3.2 9.6l6.1-.9z"/>
</symbol>
<symbol id="ic-flag" viewBox="0 0 24 24"><path d="M5.5 21.5V3"/><path d="M5.5 4.2h12l-2.3 3.9 2.3 3.9h-12"/></symbol>
<symbol id="ic-gear" viewBox="0 0 24 24">
  <circle cx="12" cy="12" r="3.1"/>
  <path d="M19.1 14.8a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-2.7 1.1v.3a2 2 0 1 1-4 0v-.2a1.6 1.6 0 0 0-2.8-1.1l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.6 1.6 0 0 0-1.1-2.7h-.3a2 2 0 1 1 0-4h.2a1.6 1.6 0 0 0 1.1-2.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.6 1.6 0 0 0 2.7-1.1v-.3a2 2 0 1 1 4 0v.2a1.6 1.6 0 0 0 2.8 1.1l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0 1.1 2.7h.3a2 2 0 1 1 0 4h-.2a1.6 1.6 0 0 0-1.4.9Z"/>
</symbol>
<symbol id="ic-sound-on" viewBox="0 0 24 24">
  <path d="M11 4.6 6.2 8.8H3v6.4h3.2L11 19.4V4.6Z"/>
  <path d="M15.3 9.2a4 4 0 0 1 0 5.6"/><path d="M18.2 6.3a8 8 0 0 1 0 11.4"/>
</symbol>
<symbol id="ic-sound-off" viewBox="0 0 24 24">
  <path d="M11 4.6 6.2 8.8H3v6.4h3.2L11 19.4V4.6Z"/><path d="m15.6 9.4 5 5.2"/><path d="m20.6 9.4-5 5.2"/>
</symbol>
<symbol id="ic-pulse" viewBox="0 0 24 24"><path d="M2.6 12.4h4L8.8 6l3.2 12 2.7-7.4 1.6 1.8h5.1"/></symbol>
<symbol id="ic-chest" viewBox="0 0 24 24">
  <path d="M3 9.4h18V20H3z"/><path d="m3 9.4 2.2-4.6h13.6L21 9.4"/><path d="M3 13.2h18"/>
  <path d="M10.3 11.3h3.4v4h-3.4z"/>
</symbol>
<symbol id="ic-swords" viewBox="0 0 24 24">
  <path d="M18.6 3.4h2v2L12.4 13.6 10.4 11.6Z"/><path d="M5.4 3.4h-2v2l8.2 8.2 2-2Z"/>
  <path d="m8.6 15.4-4.4 4.4"/><path d="m15.4 15.4 4.4 4.4"/>
</symbol>
<symbol id="ic-check" viewBox="0 0 24 24"><path d="m4.4 12.6 5 5.1L19.8 6.6"/></symbol>
<symbol id="ic-x" viewBox="0 0 24 24"><path d="m6 6 12 12"/><path d="M18 6 6 18"/></symbol>
<symbol id="ic-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.8"/><path d="M12 6.6V12l3.6 2.2"/></symbol>
<symbol id="ic-users" viewBox="0 0 24 24">
  <path d="M15.8 19.6v-1.4a4.2 4.2 0 0 0-4.2-4.2H6.8a4.2 4.2 0 0 0-4.2 4.2v1.4"/>
  <circle cx="9.2" cy="7.4" r="3.6"/><path d="M17 4a3.6 3.6 0 0 1 0 7"/>
  <path d="M21.4 19.6v-1.4a4.2 4.2 0 0 0-3.1-4"/>
</symbol>
<symbol id="ic-user" viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4.6 20a7.4 7.4 0 0 1 14.8 0"/></symbol>
<symbol id="ic-map" viewBox="0 0 24 24">
  <path d="M9 3.6 3 6.2v14.2L9 17.8l6 2.6 6-2.6V3.6L15 6.2Z"/><path d="M9 3.6v14.2"/><path d="M15 6.2v14.2"/>
</symbol>
<symbol id="ic-qr" viewBox="0 0 24 24">
  <path d="M3.6 3.6h6.2v6.2H3.6z"/><path d="M14.2 3.6h6.2v6.2h-6.2z"/><path d="M3.6 14.2h6.2v6.2H3.6z"/>
  <path d="M14.2 14.2h2.8v2.8h-2.8z"/><path d="M20.4 14.2v6.2h-6.2"/>
</symbol>
<symbol id="ic-copy" viewBox="0 0 24 24"><path d="M9 9h11.4v11.4H9z"/><path d="M15 5.4H3.6V17"/></symbol>
<symbol id="ic-download" viewBox="0 0 24 24"><path d="M12 3.6v11"/><path d="m7.4 10.2 4.6 4.4 4.6-4.4"/><path d="M4 20h16"/></symbol>
<symbol id="ic-play" viewBox="0 0 24 24"><path d="M7.6 4.4 19.4 12 7.6 19.6Z"/></symbol>
<symbol id="ic-stop" viewBox="0 0 24 24"><path d="M6.4 6.4h11.2v11.2H6.4z"/></symbol>
<symbol id="ic-refresh" viewBox="0 0 24 24"><path d="M20.4 12a8.4 8.4 0 1 1-2.5-6"/><path d="M19 2.8v4.6h-4.6"/></symbol>
<symbol id="ic-sparkle" viewBox="0 0 24 24">
  <path d="m10 3 1.6 4.4L16 9l-4.4 1.6L10 15l-1.6-4.4L4 9l4.4-1.6z"/>
  <path d="m17.4 13.6.9 2.3 2.3.9-2.3.9-.9 2.3-.9-2.3-2.3-.9 2.3-.9z"/>
</symbol>
<symbol id="ic-key" viewBox="0 0 24 24"><circle cx="8" cy="15.4" r="4.2"/><path d="m11.1 12.4 9-9"/><path d="m17.4 6.1 2 2"/><path d="m14.5 9 2 2"/></symbol>
<symbol id="ic-eye" viewBox="0 0 24 24"><path d="M2.4 12S6 5.6 12 5.6 21.6 12 21.6 12 18 18.4 12 18.4 2.4 12 2.4 12Z"/><circle cx="12" cy="12" r="3"/></symbol>
<symbol id="ic-pencil" viewBox="0 0 24 24"><path d="M4 20h4.3L20 8.3 15.7 4 4 15.7Z"/><path d="m14.2 5.6 4.2 4.2"/></symbol>
<symbol id="ic-book" viewBox="0 0 24 24"><path d="M4 5.2A2.2 2.2 0 0 1 6.2 3H20v15.2H6.2A2.2 2.2 0 0 0 4 20.4Z"/><path d="M20 18.2H6.2"/></symbol>
<symbol id="ic-target" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.6"/><circle cx="12" cy="12" r="4.4"/><circle cx="12" cy="12" r="1" fill="currentColor"/></symbol>
<symbol id="ic-bolt" viewBox="0 0 24 24"><path d="M13.4 2.8 5.2 14h6.2l-1 7.2L18.8 10h-6.2z"/></symbol>
<symbol id="ic-home" viewBox="0 0 24 24"><path d="m3.4 11 8.6-7.4 8.6 7.4"/><path d="M6.4 9.2V20h11.2V9.2"/></symbol>
<symbol id="ic-plus" viewBox="0 0 24 24"><path d="M12 5v14"/><path d="M5 12h14"/></symbol>
<symbol id="ic-list" viewBox="0 0 24 24"><path d="M4 6.6h16"/><path d="M4 12h16"/><path d="M4 17.4h10"/></symbol>
<symbol id="ic-chart" viewBox="0 0 24 24"><path d="M3.4 20.2h17.2"/><path d="M6.4 20.2V11"/><path d="M12 20.2V4.4"/><path d="M17.6 20.2v-6.4"/></symbol>
<symbol id="ic-bulb" viewBox="0 0 24 24">
  <path d="M12 3a6.2 6.2 0 0 1 3.6 11.2c-.7.5-1.1 1.3-1.1 2.1H9.5c0-.8-.4-1.6-1.1-2.1A6.2 6.2 0 0 1 12 3Z"/>
  <path d="M9.6 19.2h4.8"/><path d="M10.6 21.6h2.8"/>
</symbol>
<symbol id="ic-shield" viewBox="0 0 24 24"><path d="m12 3 7.6 3v5.8c0 4.6-3.2 8-7.6 9.2-4.4-1.2-7.6-4.6-7.6-9.2V6Z"/></symbol>
<symbol id="ic-signpost" viewBox="0 0 24 24">
  <path d="M12 3v18"/><path d="M12 5.4h7.2l2 2.6-2 2.6H12"/><path d="M12 13h-7.2l-2 2.6 2 2.6H12"/>
</symbol>
<symbol id="ic-leaf" viewBox="0 0 24 24"><path d="M20.4 3.6C11 4.1 4.6 8.4 4.6 15.4a5 5 0 0 0 5 5c7 0 11.4-6.4 10.8-16.8Z"/><path d="M4.6 20.4 13 12"/></symbol>
<symbol id="ic-grid" viewBox="0 0 24 24"><path d="M4 4h7v7H4z"/><path d="M13 4h7v7h-7z"/><path d="M4 13h7v7H4z"/><path d="M13 13h7v7h-7z"/></symbol>
<symbol id="ic-link" viewBox="0 0 24 24"><path d="M9.8 13.4a4 4 0 0 0 5.8.4l2.6-2.6a4 4 0 1 0-5.6-5.6l-1.4 1.4"/><path d="M14.2 10.6a4 4 0 0 0-5.8-.4L5.8 12.8a4 4 0 1 0 5.6 5.6l1.4-1.4"/></symbol>
<symbol id="ic-timer" viewBox="0 0 24 24"><path d="M9.4 2.6h5.2"/><circle cx="12" cy="13.6" r="7.6"/><path d="M12 9.8v3.8l2.6 1.6"/></symbol>
</defs>
</svg>
"""


# ---------------------------------------------------------------------------
# 6. The animated world backdrop markup
# ---------------------------------------------------------------------------

WORLD_BACKDROP = """
<div class="rmWorld" aria-hidden="true">
  <div class="sun"></div>
  <div class="cloud c1"><i></i></div>
  <div class="cloud c2"><i></i></div>
  <div class="cloud c3"><i></i></div>
  <div class="cloud c4"><i></i></div>
  <div class="cloud c5"><i></i></div>
  <svg class="hills" viewBox="0 0 1440 190" preserveAspectRatio="none">
    <path d="M0 150 L0 96 C120 52 232 118 352 96 C470 74 540 24 664 44 C788 64 840 120 964 112 C1092 104 1170 54 1286 62 C1364 68 1402 92 1440 104 L1440 190 L0 190 Z"
          fill="#8ed173"/>
    <path d="M0 190 L0 132 C150 110 252 150 390 138 C520 126 604 92 736 104 C870 116 944 152 1076 144 C1204 136 1316 108 1440 128 L1440 190 Z"
          fill="#6fbc4e"/>
  </svg>
  <div class="ground"></div>
  <svg class="fence" viewBox="0 0 1440 54" preserveAspectRatio="none">
    <g fill="#c8874d" stroke="#6b3d18" stroke-width="3">
      <rect x="0" y="16" width="1440" height="9" rx="4"/>
      <rect x="0" y="34" width="1440" height="9" rx="4"/>
    </g>
    <g fill="#d8975c" stroke="#6b3d18" stroke-width="3">
      <rect x="60" y="4" width="15" height="48" rx="5"/><rect x="300" y="4" width="15" height="48" rx="5"/>
      <rect x="540" y="4" width="15" height="48" rx="5"/><rect x="780" y="4" width="15" height="48" rx="5"/>
      <rect x="1020" y="4" width="15" height="48" rx="5"/><rect x="1260" y="4" width="15" height="48" rx="5"/>
    </g>
  </svg>
  <svg class="tree t1" style="left:4%" width="104" height="128" viewBox="0 0 104 128">
    <rect x="44" y="76" width="17" height="48" rx="6" fill="#9c6232" stroke="#1e2a38" stroke-width="3.4"/>
    <circle cx="52" cy="48" r="34" fill="#5fbf43" stroke="#1e2a38" stroke-width="3.4"/>
    <circle cx="28" cy="62" r="21" fill="#54ad3a" stroke="#1e2a38" stroke-width="3.4"/>
    <circle cx="76" cy="62" r="21" fill="#54ad3a" stroke="#1e2a38" stroke-width="3.4"/>
    <circle cx="42" cy="38" r="9" fill="#8ade63" stroke="none" opacity=".75"/>
  </svg>
  <svg class="tree t2" style="right:6%" width="88" height="112" viewBox="0 0 88 112">
    <rect x="37" y="68" width="14" height="42" rx="5" fill="#9c6232" stroke="#1e2a38" stroke-width="3.2"/>
    <path d="M44 4 76 48H12Z" fill="#4fae38" stroke="#1e2a38" stroke-width="3.2" stroke-linejoin="round"/>
    <path d="M44 28 80 76H8Z" fill="#5fbf43" stroke="#1e2a38" stroke-width="3.2" stroke-linejoin="round"/>
  </svg>
  <svg class="tree t3" style="left:26%" width="68" height="86" viewBox="0 0 68 86">
    <rect x="28" y="52" width="12" height="32" rx="5" fill="#9c6232" stroke="#1e2a38" stroke-width="3"/>
    <circle cx="34" cy="32" r="24" fill="#6ac94b" stroke="#1e2a38" stroke-width="3"/>
    <circle cx="27" cy="24" r="7" fill="#9ae56f" stroke="none" opacity=".8"/>
  </svg>
  <svg class="tree t4" style="right:28%" width="60" height="78" viewBox="0 0 60 78">
    <rect x="24" y="48" width="11" height="28" rx="4" fill="#9c6232" stroke="#1e2a38" stroke-width="2.8"/>
    <circle cx="30" cy="30" r="21" fill="#58bb3f" stroke="#1e2a38" stroke-width="2.8"/>
  </svg>
  <svg class="tuft" style="left:15%" width="46" height="26" viewBox="0 0 46 26">
    <path d="M6 25c0-9 3-15 6-19 1 7 1 12 0 19M20 25c0-11 4-18 8-23 1 9 1 15-1 23M34 25c0-8 3-13 6-17 1 6 1 11 0 17"
          fill="none" stroke="#2f7a1d" stroke-width="4" stroke-linecap="round"/>
  </svg>
  <svg class="tuft" style="right:17%" width="40" height="22" viewBox="0 0 46 26">
    <path d="M6 25c0-9 3-15 6-19 1 7 1 12 0 19M20 25c0-11 4-18 8-23 1 9 1 15-1 23M34 25c0-8 3-13 6-17 1 6 1 11 0 17"
          fill="none" stroke="#2f7a1d" stroke-width="4" stroke-linecap="round"/>
  </svg>
  <svg class="tuft" style="left:52%" width="36" height="20" viewBox="0 0 46 26">
    <path d="M6 25c0-9 3-15 6-19 1 7 1 12 0 19M20 25c0-11 4-18 8-23 1 9 1 15-1 23M34 25c0-8 3-13 6-17 1 6 1 11 0 17"
          fill="none" stroke="#2f7a1d" stroke-width="4" stroke-linecap="round"/>
  </svg>
  <span class="spark" style="left:18%;top:22%;animation-delay:-.4s"></span>
  <span class="spark" style="left:62%;top:14%;animation-delay:-1.7s"></span>
  <span class="spark" style="left:83%;top:31%;animation-delay:-2.9s"></span>
  <span class="spark" style="left:37%;top:38%;animation-delay:-3.6s"></span>
</div>
"""


def icon(name: str, extra: str = "") -> str:
    """Return markup for one icon from the sprite."""
    cls = f"ic {extra}".strip()
    return f'<svg class="{cls}" aria-hidden="true"><use href="#ic-{name}"/></svg>'


def shared_css() -> str:
    """Tokens + animations + base + components, in cascade order."""
    return TOKENS_CSS + ANIMATIONS_CSS + BASE_CSS + COMPONENTS_CSS
