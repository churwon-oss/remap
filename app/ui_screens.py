"""ReMap screen styles — one file per role, all built on `ui_theme` tokens.

`ui_theme` defines the vocabulary (colour, outline, shadow, button, panel).
This module only arranges those parts into the actual ReMap screens:

    STUDENT_CSS   gate / lobby, question workshop, play HUD, battle, ceremony
    TEACHER_CSS   game lobby setup, invite board, game-master operating view
    CEREMONY_CSS  the stand-alone teacher ceremony window

`WORLD_CANVAS_JS` is the shared canvas painter for the game map.  It only
draws; every rule about where a player may stand still comes from the server.
"""

from __future__ import annotations

# ===========================================================================
#  STUDENT
# ===========================================================================

STUDENT_CSS = """
body{min-height:100vh}
.topLeaveBtn{display:none;min-height:40px;padding:8px 16px;font-size:var(--rm-fs-mini);
  background:linear-gradient(180deg,#fff0ec,#ffb9a7 60%,var(--rm-accent));color:#5c1b0c}
body.show-top-leave .topLeaveBtn{display:inline-flex}

/* =======================================================================
   GATE — the first thing a student sees: a signposted way into the game
   ==================================================================== */
/* the gate is the document's landing state; every other screen is toggled
   by the game script, which sets display directly */
#joinScreen{
  display:flex;flex-direction:column;align-items:center;justify-content:flex-start;
  gap:14px;padding:26px 16px 56px;min-height:calc(100vh - 62px)}
.joinGate{display:flex;flex-direction:column;align-items:center;gap:6px;text-align:center;
  animation:rmDropIn .45s var(--rm-ease-pop) both}
.joinGate .gateMark{display:inline-flex;align-items:center;gap:10px}
.joinGate .gateMark .ic{width:54px;height:54px;color:var(--rm-primary);
  filter:drop-shadow(0 4px 0 rgba(30,42,56,.3));animation:rmFloat 4.2s ease-in-out infinite}
.joinGate h1{font-size:clamp(38px,8.5vw,70px);letter-spacing:-2.5px;margin:0}
.joinGate .gateSub{
  display:inline-flex;align-items:center;gap:7px;padding:6px 18px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper-edge));
  font-size:var(--rm-fs-mini);font-weight:900;color:var(--rm-ink);
  box-shadow:0 3px 0 rgba(30,42,56,.26)}
.mascotLineup{display:flex;align-items:flex-end;justify-content:center;gap:clamp(6px,1.6vw,14px)}
.mascotLineup img{
  width:var(--mascot,74px);height:var(--mascot,74px);display:block;
  filter:drop-shadow(0 8px 7px rgba(30,42,56,.26));
  animation:rmFloat 3.4s ease-in-out infinite;
  animation-delay:calc(var(--i,0) * -0.55s)}
.joinMascotLineup{--mascot:clamp(50px,14vw,84px);margin:2px auto -6px}
.joinMascotStage{position:relative;display:flex;flex-direction:column;align-items:center}
.joinMascotStage::after{content:"";width:min(400px,80vw);height:17px;border-radius:50%;
  background:radial-gradient(ellipse,rgba(30,42,56,.26),transparent 70%)}

#joinScreen .card{width:min(540px,100%);padding:20px 20px 22px}
.joinTicketHead{display:flex;align-items:center;gap:9px;margin:-2px 0 4px}
.joinTicketHead h1{font-size:23px;color:var(--rm-ink)}
.joinTicketHead .ic{width:26px;height:26px;color:var(--rm-support-dark)}
.stack{display:grid;gap:11px;margin-top:14px}
#roomCode{font-size:28px;font-weight:900;text-align:center;letter-spacing:9px;
  text-transform:uppercase;min-height:62px;padding-left:9px}
#checkRoomBtn{min-height:56px;font-size:17px}
#roomInfo{min-height:18px;text-align:center}

.studyMeta{
  margin-top:14px;padding:12px 14px;text-align:center;
  border:var(--rm-bw-s) dashed rgba(30,42,56,.3);border-radius:var(--rm-r-tile);
  background:repeating-linear-gradient(45deg,rgba(255,255,255,.7) 0 12px,rgba(243,230,203,.55) 12px 24px)}
.studyHeadline{font-size:14px;font-weight:900;color:var(--rm-ink)}
.studySubtitle{font-size:var(--rm-fs-mini);font-weight:800;color:var(--rm-text-mute);margin-top:3px}
.studyScope{font-size:var(--rm-fs-micro);font-weight:800;color:var(--rm-ink-faint);margin-top:5px;line-height:1.5}

/* =======================================================================
   WORKSHOP — "내 문제 만들기": a quest board, not a form
   ==================================================================== */
#prepScreen{display:none;justify-content:center;align-items:flex-start;
  padding:18px 14px 54px;min-height:calc(100vh - 62px)}
#prepScreen .card{width:min(1180px,100%);padding:20px}
.prepTitleRow{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.prepTitleRow h1{font-size:clamp(21px,3.4vw,28px);color:var(--rm-ink)}
.prepTitleRow .ic{width:30px;height:30px;color:var(--rm-secondary-dark)}
.row{display:flex;gap:12px;flex-wrap:wrap}
.prepLayout{display:grid;grid-template-columns:minmax(0,340px) minmax(0,1fr);gap:13px;margin-top:14px}
.prepInfoPanel,.prepQuestionPanel{min-width:0}

/* room facts as little hanging wooden tags */
.infoGrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.infoCard{
  position:relative;padding:9px 10px;text-align:center;
  border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#fffdf7,var(--rm-paper));
  box-shadow:0 3px 0 rgba(30,42,56,.2)}
.infoCard .label{display:block;font-size:var(--rm-fs-micro);font-weight:900;color:var(--rm-text-mute);
  letter-spacing:-.5px;line-height:1.2;word-break:keep-all}
.infoCard .value{display:block;margin-top:4px;font-size:17px;font-weight:900;color:var(--rm-ink);
  line-height:1.1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.infoTitleCard{grid-column:1/-1;background:linear-gradient(180deg,#fff3c4,var(--rm-primary));
  border-color:var(--rm-ink)}
.infoTitleCard .value{font-size:22px}

#teamSection{margin-top:14px}
.prepSubLabel{display:flex;align-items:center;gap:6px;font-size:var(--rm-fs-mini);font-weight:900;
  color:var(--rm-ink);margin-bottom:7px}
.prepSubLabel .ic{width:17px;height:17px;color:var(--rm-support-dark)}
.teamWrap{display:flex;flex-wrap:wrap;gap:8px}
.teamBtn{min-height:44px;padding:9px 17px;border-radius:12px 12px 4px 12px;
  color:#fff;text-shadow:0 1px 0 rgba(30,42,56,.5)}
.teamBtn.active{transform:translateY(-3px);
  box-shadow:0 8px 0 rgba(30,42,56,.34),0 0 0 4px var(--rm-primary),0 14px 22px rgba(30,42,56,.24)}
.colorWrap{display:flex;flex-wrap:wrap;gap:7px;margin-top:9px}
.colorBtn{width:38px;height:38px;min-height:38px;padding:0;border-radius:11px;
  box-shadow:0 3px 0 rgba(30,42,56,.3),inset 0 2px 0 rgba(255,255,255,.4)}
.colorBtn:hover{transform:translateY(-3px) rotate(-4deg)}
.colorBtn.active{transform:translateY(-4px) scale(1.06);
  box-shadow:0 6px 0 rgba(30,42,56,.3),0 0 0 4px var(--rm-primary)}

/* each question is a mission slip torn off a pad */
.prepQuestionPanel>div:first-child{display:flex;justify-content:space-between;align-items:center;gap:9px}
#questionsList{display:grid;gap:11px;margin-top:11px;max-height:min(58vh,560px);overflow:auto;padding-right:3px}
.qitem{
  position:relative;padding:12px 13px 13px;
  border:var(--rm-line);border-radius:7px 17px 7px 17px;
  background:linear-gradient(180deg,#fffdf7,var(--rm-cream) 60%,var(--rm-paper));
  box-shadow:var(--rm-drop-sm);
  animation:rmRise .26s var(--rm-ease-out) both}
.qitem::before{content:"";position:absolute;left:0;top:14px;bottom:14px;width:5px;border-radius:0 4px 4px 0;
  background:repeating-linear-gradient(180deg,var(--rm-accent) 0 9px,transparent 9px 18px)}
.qitemHead{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px}
.qitemHead strong{display:flex;align-items:center;gap:6px;font-size:15px;color:var(--rm-ink)}
.qitemHead .ic{width:18px;height:18px;color:var(--rm-accent-dark)}
.questionChoiceRow{display:flex;align-items:center;gap:7px;margin-top:7px}
.choiceBadge{
  width:30px;height:30px;flex:none;display:grid;place-content:center;
  border:var(--rm-line-s);border-radius:9px;
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper-edge));
  font-weight:900;font-size:13px;color:var(--rm-ink);box-shadow:0 2px 0 rgba(30,42,56,.24)}
.questionChoiceRow input[type=text],.questionChoiceRow input:not([type]){min-height:42px}
.answerRadioLabel{
  display:inline-flex;align-items:center;gap:5px;flex:none;padding:6px 10px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);cursor:pointer;
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper-edge));
  font-size:var(--rm-fs-micro);font-weight:900;color:var(--rm-ink-soft);
  box-shadow:0 2px 0 rgba(30,42,56,.2);transition:background var(--rm-t),color var(--rm-t)}
.answerRadioLabel:has(input:checked){
  background:linear-gradient(180deg,var(--rm-secondary-light),var(--rm-secondary));color:#0f2d12}
.prepActions{display:flex;gap:11px;justify-content:flex-end;margin-top:16px}
#joinBtn{min-height:56px;padding:13px 34px;font-size:17px;
  background:linear-gradient(180deg,var(--rm-secondary-light),var(--rm-secondary) 46%,var(--rm-secondary-dark));
  color:#0f2d12}

/* =======================================================================
   PLAY — map centre stage, HUD plates either side
   ==================================================================== */
#gameScreen{
  display:none;grid-template-columns:260px minmax(0,1fr) 278px;gap:11px;
  padding:11px;height:calc(100vh - 62px);align-items:stretch}
.studentCol{display:flex;flex-direction:column;gap:9px;min-height:0;overflow:auto;padding-right:2px}
.studentCol .panel{padding:11px 12px}
.studentCol .panel>h3{font-size:13.5px;margin-bottom:9px;padding-bottom:7px}
.studentMain{min-width:0;min-height:0;display:flex;align-items:center;justify-content:center}
/* the board hugs the map instead of stretching, so the world stays visible
   around it rather than a slab of empty panel */
.studentMapPanel{flex:0 1 auto;width:100%;max-height:100%;display:flex;flex-direction:column;
  min-width:0;min-height:0;padding:12px}

.statHero{
  display:flex;flex-direction:column;gap:1px;padding:10px 12px;margin-bottom:8px;
  border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,var(--rm-primary-light),var(--rm-primary));
  box-shadow:0 3px 0 rgba(30,42,56,.26)}
.statHero .mini{color:#7a5a06;font-size:var(--rm-fs-micro)}
.statHero strong{font-size:20px;font-weight:900;color:var(--rm-ink);line-height:1.15;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#topInfo .rankItem span{display:flex;align-items:center;gap:5px}
#topInfo .rankItem .ic{width:15px;height:15px;color:var(--rm-support-dark)}
#topInfo .rankItem strong{font-size:17px}
.leaveWrap{margin-top:auto;padding-top:4px}
.leaveWrap #leaveBtn{width:100%}
#rankingList,#teamRankingList,#battleList{max-height:30vh;overflow:auto}
#logList{max-height:26vh;overflow:auto}

/* mobile joystick, drawn like a rubber game pad */
#touchMovePad{
  display:none;position:fixed;left:0;top:0;width:134px;height:134px;margin:-67px 0 0 -67px;
  z-index:40;pointer-events:none;touch-action:none;user-select:none;-webkit-user-select:none;
  opacity:0;transform:scale(.9);transition:opacity .1s ease,transform .1s ease}
#touchMovePad.active{display:block;opacity:1;transform:scale(1)}
/* the pad sits on top of the map, so it stays light enough to see through */
#touchMovePad .joyBase{position:absolute;inset:0;border-radius:50%;
  border:var(--rm-bw) solid var(--rm-ink);
  background:radial-gradient(circle at 50% 36%,rgba(255,250,240,.52),rgba(255,236,196,.38) 58%,rgba(216,167,92,.44));
  box-shadow:0 5px 0 rgba(30,42,56,.24),0 12px 22px rgba(30,42,56,.22),inset 0 -5px 0 rgba(141,85,38,.18)}
#touchMovePad .joyHint{position:absolute;left:50%;top:50%;width:13px;height:13px;margin:-6.5px 0 0 -6.5px;
  border-radius:50%;background:rgba(30,42,56,.26)}
#touchMovePad .joyKnob{position:absolute;left:50%;top:50%;width:60px;height:60px;margin:-30px 0 0 -30px;
  border-radius:50%;border:var(--rm-bw) solid var(--rm-ink);
  background:linear-gradient(180deg,var(--rm-primary-light),var(--rm-primary) 50%,var(--rm-primary-dark));
  box-shadow:0 4px 0 rgba(30,42,56,.34),inset 0 3px 0 rgba(255,255,255,.55);transform:translate(0,0)}

/* =======================================================================
   BATTLE — a short, loud arena moment
   ==================================================================== */
#battleOverlay{
  display:none;position:fixed;inset:0;z-index:55;align-items:center;justify-content:center;padding:16px;
  background:radial-gradient(circle at 50% 44%,rgba(255,214,122,.22),transparent 48%),rgba(14,24,36,.82)}
#battleOverlay::before{
  content:"";position:absolute;width:150vmax;height:150vmax;left:50%;top:50%;margin:-75vmax 0 0 -75vmax;
  background:repeating-conic-gradient(from 0deg,rgba(255,232,160,.07) 0deg 8deg,transparent 8deg 16deg);
  animation:rmRayTurn 52s linear infinite;pointer-events:none}
#battleCard{
  position:relative;width:min(780px,95vw);max-height:92vh;overflow:auto;padding:20px;
  border:var(--rm-bw-l) solid var(--rm-ink);border-radius:var(--rm-r-stage);
  background:linear-gradient(180deg,#fffdf8,var(--rm-cream) 52%,var(--rm-paper));
  box-shadow:0 12px 0 rgba(30,42,56,.28),0 30px 56px rgba(16,28,42,.46);
  animation:rmDropIn .26s var(--rm-ease-pop)}
#battleCard.intro{width:min(700px,94vw);text-align:center;overflow:hidden}
.battleHeader{display:flex;align-items:flex-start;justify-content:space-between;gap:11px;margin-bottom:9px}
.battleTitleText{display:flex;align-items:center;gap:8px;margin:0;font-size:21px;color:var(--rm-ink)}
.battleTitleText .ic{width:24px;height:24px;color:var(--rm-accent-dark)}
.battleTimerPill{
  display:inline-flex;align-items:center;gap:6px;min-width:106px;justify-content:center;
  padding:8px 13px;flex:none;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,#fff0bb,var(--rm-primary));
  font-weight:900;font-size:15px;color:var(--rm-ink);font-variant-numeric:tabular-nums;
  box-shadow:0 3px 0 rgba(30,42,56,.26)}
.battleTimerPill.hurry{background:linear-gradient(180deg,var(--rm-accent-light),var(--rm-accent));
  color:#fff;animation:rmNudge .7s ease-in-out infinite}
.battleProgressBar{height:13px;margin:7px 0 13px;overflow:hidden;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);background:var(--rm-shade);
  box-shadow:var(--rm-inset-deep)}
.battleProgressBar span{display:block;height:100%;border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,var(--rm-secondary-light),var(--rm-secondary-dark));
  transition:width .3s var(--rm-ease-out)}
.battleQuestionBox{
  padding:16px 17px;margin-bottom:13px;font-size:clamp(17px,2.6vw,22px);line-height:1.5;
  font-weight:900;color:var(--rm-ink);
  border:var(--rm-line);border-radius:9px 21px 9px 21px;
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper));
  box-shadow:inset 0 3px 0 rgba(255,255,255,.7),0 4px 0 rgba(30,42,56,.17)}

/* the 0.9s VS stage */
.battleVsWrap{padding:0;margin-bottom:13px;border:0;background:none;box-shadow:none;text-align:center}
.battleVsStage{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:10px;
  padding:24px 4px 14px}
.vsSide{display:flex;flex-direction:column;align-items:center;gap:7px;min-width:0}
.vsSide.me{animation:rmSlamLeft .42s var(--rm-ease-pop) both}
.vsSide.foe{animation:rmSlamRight .42s var(--rm-ease-pop) both}
.vsSide .vsAvatar{width:76px;height:76px;border:var(--rm-line);border-radius:19px;
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper-edge));
  box-shadow:0 5px 0 rgba(30,42,56,.26);display:grid;place-content:center}
.vsSide .vsAvatar .ic{width:44px;height:44px;color:var(--rm-support-dark)}
.vsSide .vsAvatar img{width:58px;height:58px;display:block;
  filter:drop-shadow(0 4px 0 rgba(30,42,56,.2));animation:rmFloat 2.4s ease-in-out infinite}
.vsSide.foe .vsAvatar img{animation-delay:-1.2s}
.vsSide .vsName{max-width:100%;font-size:clamp(17px,3.4vw,26px);font-weight:900;color:var(--rm-ink);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vsSide .vsRole{font-size:var(--rm-fs-micro);font-weight:900;color:var(--rm-text-mute)}
.vsStamp{
  display:grid;place-content:center;width:92px;height:92px;flex:none;
  border:var(--rm-bw-l) solid var(--rm-ink);border-radius:50%;
  background:radial-gradient(circle at 42% 34%,#fff3c4,var(--rm-accent) 62%,var(--rm-accent-dark));
  color:#fff;font-size:34px;font-weight:900;letter-spacing:-1px;
  text-shadow:0 2px 0 rgba(30,42,56,.5);
  box-shadow:0 6px 0 rgba(30,42,56,.32),0 14px 24px rgba(209,61,34,.4);
  animation:rmVsStamp .46s var(--rm-ease-pop) both}
.battleVsSub{margin-top:14px;font-weight:900;color:var(--rm-text-mute)}
.battleVsText{font-size:clamp(26px,6vw,46px);font-weight:900;color:var(--rm-ink)}

/* answer buttons: big, obviously tappable game choices */
#battleChoices{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.choice{
  display:flex!important;align-items:center;gap:10px;width:100%;min-height:62px;
  padding:12px 14px;text-align:left;justify-content:flex-start;
  border-radius:13px 19px 13px 19px;
  background:linear-gradient(180deg,#ffffff,#eaf6ff 52%,#c6e6fb);
  color:var(--rm-ink);font-size:16px;line-height:1.35;white-space:normal}
.choice .choiceNo{
  width:30px;height:30px;flex:none;display:grid;place-content:center;
  border:var(--rm-line-s);border-radius:9px;
  background:linear-gradient(180deg,#fff0bb,var(--rm-primary));
  font-size:14px;font-weight:900;box-shadow:0 2px 0 rgba(30,42,56,.26)}
.choice .choiceText{min-width:0;flex:1;font-weight:900}
.choice.selected{background:linear-gradient(180deg,#fff3c4,var(--rm-primary) 60%,var(--rm-primary-dark))}
.choice.correct{background:linear-gradient(180deg,var(--rm-secondary-light),var(--rm-secondary) 55%,var(--rm-secondary-dark));
  color:#0d2a0c;animation:rmGoodBounce .5s var(--rm-ease-pop)}
.choice.correct .choiceNo{background:linear-gradient(180deg,#fff,#d6f8cb)}
.choice.wrong{background:linear-gradient(180deg,var(--rm-accent-light),var(--rm-accent) 55%,var(--rm-accent-dark));
  color:#fff;animation:rmShake .42s ease}
.choice.wrong .choiceNo{background:linear-gradient(180deg,#fff,#ffd9cf)}
.choice.locked{pointer-events:none;filter:saturate(.85)}

#battleEffect{
  position:fixed;left:50%;top:46%;z-index:62;display:none;padding:16px 36px;
  transform:translate(-50%,-50%);
  font-size:clamp(34px,8vw,74px);font-weight:900;letter-spacing:-1.5px;text-align:center;
  border:var(--rm-bw-l) solid var(--rm-ink);border-radius:22px;
  pointer-events:none;box-shadow:0 8px 0 rgba(30,42,56,.3),0 22px 40px rgba(16,28,42,.4)}
#battleEffect.success{display:block;color:#0d2a0c;
  background:linear-gradient(180deg,var(--rm-secondary-light),var(--rm-secondary-dark));
  animation:rmPopSpot .62s var(--rm-ease-pop)}
#battleEffect.error{display:block;color:#fff;
  background:linear-gradient(180deg,var(--rm-accent-light),var(--rm-accent-dark));
  animation:rmShake .62s ease}

#resultOverlay{
  display:none;position:fixed;inset:0;z-index:57;align-items:center;justify-content:center;padding:18px;
  background:radial-gradient(circle at 50% 42%,rgba(255,220,140,.26),transparent 50%),rgba(16,28,42,.62)}
.resultCard{
  width:min(540px,94vw);padding:26px 22px;text-align:center;
  border:var(--rm-bw-l) solid var(--rm-ink);border-radius:var(--rm-r-stage);
  background:linear-gradient(180deg,#fffdf8,var(--rm-cream) 55%,var(--rm-paper));
  box-shadow:0 12px 0 rgba(30,42,56,.28),0 30px 56px rgba(16,28,42,.44);
  animation:rmDropIn .3s var(--rm-ease-pop)}
.resultCard #resultTitle{font-size:clamp(34px,8vw,58px);letter-spacing:-2px;
  text-shadow:-2px 0 var(--rm-ink),2px 0 var(--rm-ink),0 -2px var(--rm-ink),0 2px var(--rm-ink),
              -2px -2px var(--rm-ink),2px -2px var(--rm-ink),-2px 2px var(--rm-ink),2px 2px var(--rm-ink),
              0 6px 0 rgba(30,42,56,.3);
  animation:rmPopSpot .42s var(--rm-ease-pop) both}
.resultCard.win #resultTitle{color:var(--rm-secondary-light)}
.resultCard.lose #resultTitle{color:var(--rm-accent-light)}
.resultCard.draw #resultTitle{color:var(--rm-support-light)}
.resultCard.win{background:linear-gradient(180deg,#f3ffe9,#d9f7c6 60%,#bdeea5)}
.resultCard.lose{background:linear-gradient(180deg,#fff4f1,#ffe2d9 60%,#ffcdbe)}
.resultCard.draw{background:linear-gradient(180deg,#f4fbff,#e0f1ff 60%,#c9e6fb)}
#resultText{font-size:15.5px;line-height:1.7;color:var(--rm-text);margin:14px 0 18px}
/* a short burst of paper confetti, only when the student actually won */
.resultBurst{position:absolute;left:50%;top:38%;width:0;height:0;pointer-events:none}
.resultBurst i{position:absolute;width:9px;height:13px;margin:-6px 0 0 -4px;border-radius:2px;opacity:0}
.resultCard.win .resultBurst i{animation:rmBurst .95s var(--rm-ease-out) both}
.resultBurst i:nth-child(1){background:var(--rm-primary);--bx:-120px;--by:-70px;--br:240deg;animation-delay:.02s}
.resultBurst i:nth-child(2){background:var(--rm-accent);--bx:-92px;--by:-104px;--br:-200deg;animation-delay:.05s}
.resultBurst i:nth-child(3){background:var(--rm-secondary);--bx:-58px;--by:-122px;--br:300deg;animation-delay:.08s}
.resultBurst i:nth-child(4){background:var(--rm-support);--bx:-22px;--by:-132px;--br:-260deg;animation-delay:.11s}
.resultBurst i:nth-child(5){background:var(--rm-primary-light);--bx:18px;--by:-134px;--br:210deg;animation-delay:.14s}
.resultBurst i:nth-child(6){background:var(--rm-accent-light);--bx:54px;--by:-120px;--br:-310deg;animation-delay:.17s}
.resultBurst i:nth-child(7){background:var(--rm-secondary-light);--bx:90px;--by:-100px;--br:260deg;animation-delay:.20s}
.resultBurst i:nth-child(8){background:var(--rm-support-light);--bx:120px;--by:-66px;--br:-230deg;animation-delay:.23s}
.resultBurst i:nth-child(9){background:var(--rm-primary);--bx:-140px;--by:-20px;--br:320deg;animation-delay:.26s}
.resultBurst i:nth-child(10){background:var(--rm-accent);--bx:142px;--by:-16px;--br:-280deg;animation-delay:.29s}
.resultBurst i:nth-child(11){background:var(--rm-secondary);--bx:-76px;--by:-46px;--br:190deg;animation-delay:.32s}
.resultBurst i:nth-child(12){background:var(--rm-support);--bx:72px;--by:-50px;--br:-340deg;animation-delay:.35s}
.resultBurst i:nth-child(13){background:var(--rm-primary-light);--bx:-34px;--by:-86px;--br:270deg;animation-delay:.38s}
.resultBurst i:nth-child(14){background:var(--rm-accent-light);--bx:34px;--by:-90px;--br:-250deg;animation-delay:.41s}
#resultText strong{font-size:19px}
#resultConfirmBtn{min-width:170px}

/* a one-second curtain so the game visibly *ends* before the stage appears */
#endTransition{position:fixed;inset:0;z-index:66;display:none;pointer-events:none;overflow:hidden}
#endTransition .curtain{
  position:absolute;left:-2%;width:104%;height:52%;
  /* stage velvet: vertical folds over a warm wood ground */
  background:
    repeating-linear-gradient(90deg,
      rgba(30,42,56,.16) 0 10px, rgba(255,255,255,.07) 10px 34px, rgba(30,42,56,.06) 34px 48px),
    linear-gradient(180deg,var(--rm-wood),var(--rm-wood-dark));
  box-shadow:0 0 44px rgba(30,42,56,.45) inset}
#endTransition .curtain.top{top:0;transform:translateY(-102%);
  border-bottom:7px solid var(--rm-primary)}
#endTransition .curtain.bottom{bottom:0;transform:translateY(102%);
  border-top:7px solid var(--rm-primary)}
#endTransition .endStamp{
  position:absolute;left:50%;top:50%;transform:translate(-50%,-50%) scale(2.4);
  opacity:0;white-space:nowrap;
  font-size:clamp(34px,9vw,78px);font-weight:900;letter-spacing:-2px;color:var(--rm-primary);
  text-shadow:-4px 0 var(--rm-ink),4px 0 var(--rm-ink),0 -4px var(--rm-ink),0 4px var(--rm-ink),
              0 12px 0 rgba(30,42,56,.4)}
#endTransition.play .curtain.top{animation:rmCurtainTop 1.15s var(--rm-ease-out) both}
#endTransition.play .curtain.bottom{animation:rmCurtainBottom 1.15s var(--rm-ease-out) both}
#endTransition.play .endStamp{animation:rmStamp 1.15s var(--rm-ease-pop) both}

/* =======================================================================
   CEREMONY (student side)
   ==================================================================== */
#endScreen{display:none;padding:18px 14px 56px}
.awardShell{width:min(1180px,100%);margin:0 auto;padding:20px}
.awardHeader{display:flex;align-items:center;justify-content:center;gap:26px;flex-wrap:wrap}
.brandMascotWrap{flex:none;animation:rmFloat 4.4s ease-in-out infinite}
.brandMascotWrap:last-child{animation-delay:-2.2s}
.brandMascot{width:72px;height:72px;filter:drop-shadow(0 7px 0 rgba(30,42,56,.2))}
.awardTitleBox{text-align:center}
.awardKicker{
  display:inline-flex;align-items:center;gap:7px;padding:6px 16px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,#fff3c4,var(--rm-primary));
  font-size:var(--rm-fs-micro);font-weight:900;letter-spacing:1px;color:var(--rm-ink);
  box-shadow:0 3px 0 rgba(30,42,56,.26)}
.awardMainTitle{margin:9px 0 4px;font-size:clamp(28px,5.4vw,46px)}
.awardSubtitle{font-size:var(--rm-fs-mini);font-weight:900;color:var(--rm-text-mute)}
.scoreRuleStrip{
  display:flex;align-items:center;justify-content:center;gap:9px;flex-wrap:wrap;
  margin:14px auto 0;padding:9px 14px;width:fit-content;max-width:100%;
  border:var(--rm-bw-s) dashed rgba(30,42,56,.32);border-radius:var(--rm-r-chip);
  background:rgba(255,255,255,.62);font-size:var(--rm-fs-mini);font-weight:900;color:var(--rm-ink-soft)}
.scoreRuleStrip b{color:var(--rm-ink)}
.scoreRuleStrip .win{color:var(--rm-secondary-dark)}
.scoreRuleStrip .draw{color:var(--rm-support-dark)}
.scoreRuleStrip .lose{color:var(--rm-accent-dark)}

.teamAwardBanner{
  display:flex;align-items:center;gap:13px;margin:15px 0 4px;padding:14px 16px;
  border:var(--rm-line);border-radius:var(--rm-r-panel);
  background:linear-gradient(180deg,#fff3c4,var(--rm-primary) 65%,var(--rm-primary-dark));
  box-shadow:var(--rm-drop)}
.teamAwardIcon{width:54px;height:54px;flex:none;display:grid;place-content:center;
  border:var(--rm-line-s);border-radius:16px;background:rgba(255,255,255,.7)}
.teamAwardIcon .ic{width:32px;height:32px;color:var(--rm-wood-dark)}
.teamAwardText{display:flex;flex-direction:column;gap:1px;min-width:0}
.teamAwardText .mini{color:#7a5a06}
.teamAwardText strong{font-size:24px;color:var(--rm-ink);line-height:1.15}
.teamAwardText span:last-child{font-size:var(--rm-fs-mini);font-weight:900;color:#6b4e06}

.awardGrid{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,.7fr);gap:13px;margin-top:14px}
.awardCard{padding:15px;border:var(--rm-line);border-radius:var(--rm-r-panel);
  background:linear-gradient(180deg,#fffdf8,var(--rm-cream) 60%,var(--rm-paper));
  box-shadow:var(--rm-drop)}
.awardSectionTitle{display:flex;align-items:center;gap:7px;margin:0 0 11px;font-size:16px;color:var(--rm-ink);
  padding-bottom:8px;border-bottom:var(--rm-bw-s) dashed rgba(30,42,56,.26)}
.awardSectionTitle .ic{width:19px;height:19px;color:var(--rm-primary-dark)}

/* podium: real blocks of different heights */
.podiumStage{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px;align-items:end;
  padding:18px 4px 0;margin-bottom:14px;border-bottom:var(--rm-bw-l) solid var(--rm-ink);
  border-radius:0 0 6px 6px}
.podiumSpot{position:relative;display:flex;flex-direction:column;align-items:center;gap:5px;text-align:center}
.podiumCharacter{position:relative;width:74px;height:74px;display:grid;place-content:center}
.podiumCharacterImg{width:68px;height:68px;filter:drop-shadow(0 7px 0 rgba(30,42,56,.22));
  animation:rmFloat 3.4s ease-in-out infinite}
.rank2 .podiumCharacterImg{animation-delay:-1.1s}
.rank3 .podiumCharacterImg{animation-delay:-2.2s}
.medalBadge{display:inline-flex;align-items:center;gap:5px;padding:4px 11px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);font-size:var(--rm-fs-micro);font-weight:900;
  background:linear-gradient(180deg,#fff,#e6eef7);color:var(--rm-ink);box-shadow:0 2px 0 rgba(30,42,56,.24)}
.medalBadge .ic{width:14px;height:14px}
.rank1 .medalBadge{background:linear-gradient(180deg,#fff3c4,var(--rm-primary));color:#5a3d00}
.rank2 .medalBadge{background:linear-gradient(180deg,#fbfdff,#cfdbe8)}
.rank3 .medalBadge{background:linear-gradient(180deg,#ffe9cf,#f0bd86)}
.podiumName{font-size:17px;font-weight:900;color:var(--rm-ink);max-width:100%;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.podiumMeta{font-size:var(--rm-fs-micro);font-weight:800;color:var(--rm-text-mute);line-height:1.4}
.podiumScore{font-size:21px;font-weight:900;color:var(--rm-primary-dark);font-variant-numeric:tabular-nums}
.podiumBase{
  width:100%;margin-top:6px;display:grid;place-content:center;
  font-size:27px;font-weight:900;color:#fff8e6;text-shadow:0 2px 0 rgba(30,42,56,.5);
  border:var(--rm-line);border-radius:9px 9px 0 0;border-bottom:0;
  background:linear-gradient(180deg,var(--rm-wood),var(--rm-wood-dark));
  box-shadow:inset 0 3px 0 rgba(255,255,255,.24)}
.rank1 .podiumBase{height:92px;background:linear-gradient(180deg,#ffd45e,var(--rm-primary-dark))}
.rank2 .podiumBase{height:68px;background:linear-gradient(180deg,#dde7f1,#9bb0c6)}
.rank3 .podiumBase{height:54px;background:linear-gradient(180deg,#f3c592,#c98a4d)}
.winnerGlow{position:absolute;left:50%;top:34px;width:160px;height:160px;transform:translate(-50%,-50%);
  border-radius:50%;pointer-events:none;
  background:radial-gradient(circle,rgba(255,221,120,.78),rgba(255,221,120,0) 68%);
  animation:rmGlowPulse 2.6s ease-in-out infinite}
.winnerCrown{position:absolute;left:50%;top:-22px;z-index:3;transform:translate(-50%,0) rotate(-7deg);
  pointer-events:none;animation:rmCrownFloat 1.9s ease-in-out infinite}
.winnerCrown .ic{width:38px;height:38px;color:var(--rm-primary);
  filter:drop-shadow(0 3px 0 rgba(30,42,56,.4))}
.winnerConfetti{position:absolute;left:50%;top:0;width:200px;height:170px;transform:translateX(-50%);
  pointer-events:none;overflow:hidden}
.confettiPiece{position:absolute;top:0;width:8px;height:12px;border-radius:2px;opacity:0;
  animation:rmConfetti 2.6s linear infinite}
.confettiPiece:nth-child(1){left:6%;background:var(--rm-primary);--cx:12px;--cr:280deg;animation-delay:0s}
.confettiPiece:nth-child(2){left:16%;background:var(--rm-accent);--cx:-16px;--cr:-320deg;animation-delay:.22s}
.confettiPiece:nth-child(3){left:26%;background:var(--rm-secondary);--cx:20px;--cr:200deg;animation-delay:.44s}
.confettiPiece:nth-child(4){left:36%;background:var(--rm-support);--cx:-10px;--cr:-240deg;animation-delay:.66s}
.confettiPiece:nth-child(5){left:46%;background:var(--rm-primary-light);--cx:16px;--cr:300deg;animation-delay:.88s}
.confettiPiece:nth-child(6){left:56%;background:var(--rm-accent-light);--cx:-20px;--cr:-280deg;animation-delay:1.1s}
.confettiPiece:nth-child(7){left:66%;background:var(--rm-secondary-light);--cx:10px;--cr:260deg;animation-delay:1.32s}
.confettiPiece:nth-child(8){left:76%;background:var(--rm-support-light);--cx:-14px;--cr:-300deg;animation-delay:1.54s}
.confettiPiece:nth-child(9){left:86%;background:var(--rm-primary);--cx:18px;--cr:240deg;animation-delay:1.76s}
.confettiPiece:nth-child(10){left:12%;background:var(--rm-support);--cx:-12px;--cr:-200deg;animation-delay:1.98s}
.confettiPiece:nth-child(11){left:62%;background:var(--rm-accent);--cx:14px;--cr:320deg;animation-delay:2.2s}
.confettiPiece:nth-child(12){left:92%;background:var(--rm-secondary);--cx:-18px;--cr:-260deg;animation-delay:2.42s}

.fullRankList{display:grid;gap:5px;max-height:330px;overflow:auto;padding-right:3px}
.wdl{display:inline-flex;align-items:center;gap:4px;margin-left:4px}
.wdl b{display:inline-grid;place-content:center;min-width:22px;height:19px;padding:0 4px;
  border:1.6px solid var(--rm-ink);border-radius:6px;font-size:var(--rm-fs-micro);font-weight:900}
.wdl .w{background:#d6f5c8;color:#1f5f17}
.wdl .d{background:#d8ecff;color:#15486e}
.wdl .l{background:#ffd9d0;color:#8a2c16}
.mvpGrid{display:grid;gap:8px}
.mvpCard{display:flex;align-items:center;gap:11px;padding:10px 12px;
  border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#fffdf7,var(--rm-paper));box-shadow:0 3px 0 rgba(30,42,56,.18)}
.mvpIcon{width:42px;height:42px;flex:none;display:grid;place-content:center;
  border:var(--rm-line-s);border-radius:12px;background:linear-gradient(180deg,#fff3c4,var(--rm-primary))}
.mvpIcon .ic{width:23px;height:23px;color:var(--rm-wood-deep)}
.mvpText{display:flex;flex-direction:column;min-width:0}
.mvpText b{font-size:16px;color:var(--rm-ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mvpText span{font-size:var(--rm-fs-micro);font-weight:800;color:var(--rm-text-mute)}
.awardLogList{display:grid;gap:5px;max-height:190px;overflow:auto;padding-right:3px}
.awardFooter{display:flex;justify-content:center;margin-top:16px}
#endHomeBtn{min-width:190px;min-height:54px;font-size:16px}

/* =======================================================================
   RESPONSIVE — phones and tablets are first-class for students
   ==================================================================== */
@media (max-width:1100px){
  #gameScreen{grid-template-columns:232px minmax(0,1fr) 248px}
  .awardGrid{grid-template-columns:1fr}
}
@media (max-width:900px){
  .topbar{height:56px;padding:0 11px;gap:8px}
  .brand{font-size:17px}.brand .ic{width:22px;height:22px}
  .prepLayout{grid-template-columns:1fr}
  #questionsList{max-height:none}
  #gameScreen{
    grid-template-columns:1fr;grid-template-rows:auto minmax(0,1fr);
    height:auto;min-height:calc(100vh - 56px);padding:9px;gap:9px}
  #studentLeft{order:1;flex-direction:row;flex-wrap:wrap;overflow:visible}
  #studentLeft .panel{flex:1 1 180px;min-width:0}
  #studentCenter{order:2}
  #studentRight{order:3;overflow:visible}
  #studentRight .panel{margin-bottom:0}
  #rankingList,#teamRankingList,#battleList,#logList{max-height:none}
  .studentCol{overflow:visible}
  #battleChoices{grid-template-columns:1fr}
  .choice{min-height:60px}
  .podiumStage{gap:5px}
  .podiumCharacterImg{width:54px;height:54px}
  .podiumName{font-size:14px}
  .podiumScore{font-size:17px}
  .rank1 .podiumBase{height:72px}.rank2 .podiumBase{height:56px}.rank3 .podiumBase{height:44px}
}
@media (max-width:760px){
  .infoGrid{grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}
  .infoCard .value{font-size:15px}
  .infoTitleCard .value{font-size:19px}
  .joinGate h1{font-size:clamp(32px,11vw,54px)}
  .prepActions{flex-direction:column-reverse}
  .prepActions button{width:100%}
  .vsSide .vsAvatar{width:60px;height:60px}
  .vsStamp{width:72px;height:72px;font-size:26px}
  .awardHeader{gap:9px}
  .brandMascot{width:52px;height:52px}
  #toast.feedback{font-size:26px;padding:14px 22px}
}
@media (max-width:430px){
  /* the top bar is tight on a phone: keep the mark, drop the duplicate wordmark */
  .brand{font-size:0;gap:0}
  .brand .ic{width:26px;height:26px}
  .mapHeader .teamPill{display:none}
  #roomCode{font-size:23px;letter-spacing:6px}
  .colorBtn{width:34px;height:34px;min-height:34px}
  .questionChoiceRow{flex-wrap:wrap}
  .questionChoiceRow input{flex:1 1 100%;order:3}
  .podiumMeta{display:none}
  .infoCard .label{font-size:10px}
}
/* phones in landscape: the map must stay the hero, so the side plates dock */
@media (orientation:landscape) and (pointer:coarse) and (max-height:520px){
  #gameScreen{grid-template-columns:minmax(0,1fr) 210px;grid-template-rows:minmax(0,1fr);
    height:calc(100vh - 56px);padding:7px;gap:7px}
  #studentLeft{display:none}
  #studentCenter{order:1}
  #studentRight{order:2;overflow:auto}
  #studentRight .panel{padding:8px 9px}
  .leaveWrap.mobileLeaveDock{position:static;margin-top:6px}
  #touchMovePad{z-index:56}
  .mapHeader{display:none}
}
@media (pointer:coarse){
  /* touch devices get the map zoom buttons, since the map is small there */
  .mapZoomControls,.teacherMapZoomControls{display:flex}
  button,.rmBtn{min-height:50px}
  .choice{min-height:64px;font-size:17px}
  .colorBtn{min-height:40px}
}
"""


# ===========================================================================
#  TEACHER
# ===========================================================================

TEACHER_CSS = """
body{min-height:100vh}
.settingsTopBtn{min-height:40px;padding:8px 15px;font-size:var(--rm-fs-mini);
  background:linear-gradient(180deg,#eafaff,#bfe8ff 55%,#8ed3f6);color:var(--rm-support-dark)}

/* =======================================================================
   GAME LOBBY — the teacher is building a game, not filling in a form
   ==================================================================== */
#createScreen{display:none;justify-content:center;align-items:flex-start;
  padding:20px 16px 56px;min-height:calc(100vh - 62px)}
.createCard{
  position:relative;width:min(1240px,100%);padding:24px;
  border:var(--rm-bw-l) solid var(--rm-ink);border-radius:var(--rm-r-stage);
  background:linear-gradient(180deg,#fffdf8,var(--rm-cream) 55%,var(--rm-paper));
  box-shadow:var(--rm-drop-lg);
  animation:rmRise .36s var(--rm-ease-out) both}
.createCard::before{
  content:"";position:absolute;left:28px;right:28px;top:-15px;height:15px;
  border:var(--rm-line-s);border-bottom:0;border-radius:11px 11px 0 0;
  background:linear-gradient(180deg,var(--rm-wood),var(--rm-wood-dark))}
.lobbyHead{display:flex;align-items:center;gap:13px;flex-wrap:wrap;margin-bottom:4px}
.lobbyHead .lobbyMark{width:54px;height:54px;flex:none;display:grid;place-content:center;
  border:var(--rm-line);border-radius:17px;
  background:linear-gradient(180deg,#fff3c4,var(--rm-primary));box-shadow:0 4px 0 rgba(30,42,56,.26)}
.lobbyHead .lobbyMark .ic{width:32px;height:32px;color:var(--rm-wood-deep)}
.createCard h1{font-size:clamp(23px,3.4vw,33px);color:var(--rm-ink);
  text-shadow:0 2px 0 rgba(255,255,255,.9),0 3px 0 rgba(30,42,56,.14)}
.createGrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:16px}
/* numbered wooden ribbons break the setup into three obvious steps */
.lobbyBar{
  display:flex;align-items:center;gap:8px;margin:6px 0 -2px;padding:7px 15px;
  border:var(--rm-line-s);border-radius:11px 11px 11px 3px;
  background:linear-gradient(180deg,var(--rm-wood),var(--rm-wood-dark));
  color:#fff7ec;font-size:13.5px;font-weight:900;letter-spacing:-.3px;
  text-shadow:0 1px 0 rgba(30,42,56,.5);
  box-shadow:0 3px 0 rgba(107,61,24,.45)}
.lobbyBar .ic{width:18px;height:18px}
.lobbyBar:first-child{margin-top:0}
.field{display:flex;flex-direction:column;gap:5px;min-width:0}
.field>label{display:flex;align-items:center;gap:5px}
.field>label .ic{width:15px;height:15px;color:var(--rm-support-dark)}
.row{display:flex;gap:11px;flex-wrap:wrap}
.createGrid>.full{grid-column:1/-1}
.row>.field{flex:1 1 180px}
.teacherRoomMetaRow{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr);gap:11px}

/* chunky option switches instead of selects */
.modeButtons,.mapButtons,.treasureModeButtons{display:flex;gap:9px;flex-wrap:wrap}
.modeBtn,.treasureModeBtn{flex:0 1 190px}
.mapBtn{flex:1 1 230px}
.modeBtn,.mapBtn,.treasureModeBtn{
  flex-basis:190px;flex-direction:column;align-items:flex-start;gap:2px;min-height:52px;padding:10px 14px;
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper) 55%,var(--rm-paper-edge));
  color:var(--rm-ink-soft);text-align:left}
.mapBtn{min-height:62px}
.modeBtn small,.mapBtn small{font-size:var(--rm-fs-micro);font-weight:800;opacity:.78}
.modeBtn.active,.mapBtn.active,.treasureModeBtn.active{
  color:var(--rm-ink);
  background:linear-gradient(180deg,#fff3c4,var(--rm-primary) 58%,var(--rm-primary-dark));
  transform:translateY(-3px);
  box-shadow:0 8px 0 rgba(30,42,56,.32),0 0 0 3px rgba(255,255,255,.7),0 15px 24px rgba(30,42,56,.2)}

/* treasure chest mode: a wooden crate section */
.treasureModeBox{
  padding:14px;border:var(--rm-line);border-radius:var(--rm-r-panel);
  background:linear-gradient(180deg,#fff4dd,#f7e2bb 60%,#eccf9c);
  box-shadow:var(--rm-drop)}
.treasureModeHeader{display:flex;align-items:flex-end;justify-content:space-between;gap:12px;flex-wrap:wrap}
.treasureModeHeader>div:first-child{flex:1 1 240px}
.treasureModeButtons{flex:0 0 auto;flex-wrap:nowrap}
.treasureModeBtn{flex:0 0 auto;min-width:148px;align-items:center}
.treasureSectionLabel{display:flex;align-items:center;gap:6px;font-size:14px;color:var(--rm-wood-deep)}
.treasureSectionLabel .ic{width:19px;height:19px}
.treasureHint{font-size:var(--rm-fs-micro);font-weight:800;color:#7a5a2c;line-height:1.45;margin-top:3px}
.treasureConfig{display:none;margin-top:13px;padding-top:13px;
  border-top:var(--rm-bw-s) dashed rgba(107,61,24,.4)}
.treasureConfig.active{display:block}
.treasureTopRow{display:grid;grid-template-columns:minmax(170px,230px) minmax(0,1fr);gap:11px;align-items:end}
.treasureEditor{display:grid;gap:10px;margin-top:11px}
.treasureItem{padding:11px;border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#fffdf7,var(--rm-cream));box-shadow:0 3px 0 rgba(107,61,24,.22)}
.treasureItemHeader{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;
  font-weight:900;color:var(--rm-wood-deep)}
.treasureItemHeader span:first-child{display:flex;align-items:center;gap:6px}
.treasureItemHeader .ic{width:18px;height:18px}
.treasureQuestionScoreRow{display:grid;grid-template-columns:minmax(0,1fr) 130px;gap:9px;align-items:start}
.treasureQuestionInput{min-height:58px}
.treasureScoreBox{display:flex;flex-direction:column;gap:5px}
.treasureChoices{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:9px}
.treasureChoiceRow{display:flex;align-items:center;gap:6px}
.treasureChoiceNo{width:28px;height:28px;flex:none;display:grid;place-content:center;
  border:var(--rm-line-s);border-radius:8px;background:linear-gradient(180deg,#fff,#f0dcb4);
  font-weight:900;font-size:12px}
.treasureAnswerPick{display:inline-flex;align-items:center;gap:4px;flex:none;padding:5px 9px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);cursor:pointer;
  background:linear-gradient(180deg,#fff,#f3e6cb);font-size:var(--rm-fs-micro);font-weight:900}
.treasureAnswerPick:has(input:checked){background:linear-gradient(180deg,var(--rm-secondary-light),var(--rm-secondary))}

.helpBox{padding:12px 14px;border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#f2fbff,#dcf0ff);box-shadow:0 3px 0 rgba(30,42,56,.14)}
.helpBox b{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--rm-support-dark)}
.teamLegend{display:flex;flex-wrap:wrap;gap:7px;margin-top:9px}
.teacherSettingsGrid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
.teacherSettingsGrid .field input{min-height:42px}
.createActions{display:flex;gap:11px;align-items:center;flex-wrap:wrap;margin-top:18px;
  padding-top:16px;border-top:var(--rm-bw-s) dashed rgba(30,42,56,.24)}
#createBtn{min-height:64px;padding:14px 42px;font-size:clamp(17px,2.3vw,22px);border-width:var(--rm-bw-l);
  border-radius:19px;letter-spacing:-.6px;
  background:linear-gradient(180deg,#ffe9a3,var(--rm-primary) 44%,var(--rm-primary-dark));
  box-shadow:0 7px 0 rgba(30,42,56,.36),0 18px 30px rgba(226,146,10,.34),var(--rm-inset)}
#createBtn:hover:not(:disabled){box-shadow:0 11px 0 rgba(30,42,56,.36),0 26px 40px rgba(226,146,10,.4),var(--rm-inset)}
#createBtn:active:not(:disabled){box-shadow:0 2px 0 rgba(30,42,56,.36),0 6px 12px rgba(226,146,10,.3),var(--rm-inset)}

.teacherFooterRow{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;
  margin-top:18px;padding-top:14px;border-top:var(--rm-bw-s) dashed rgba(30,42,56,.24)}
.teacherMascotLineup{--mascot:clamp(40px,6vw,62px);justify-content:flex-start}
.teacherFooterMeta{display:flex;flex-direction:column;gap:9px;align-items:flex-end;flex:1 1 320px}
.teacherMusicPanel{display:flex;align-items:center;gap:9px;flex-wrap:wrap;padding:8px 11px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper-edge));box-shadow:0 3px 0 rgba(30,42,56,.2)}
.musicToggleBtn{min-height:38px;padding:7px 14px;font-size:var(--rm-fs-mini);
  background:linear-gradient(180deg,var(--rm-secondary-light),var(--rm-secondary))}
.musicToggleBtn.off{background:linear-gradient(180deg,#eef2f7,#cfd9e4);color:var(--rm-ink-soft)}
.musicVolumeLabel{display:flex;align-items:center;gap:7px;font-size:var(--rm-fs-micro);font-weight:900;
  color:var(--rm-ink-soft)}
.musicVolume{width:110px}
.musicHint{font-size:var(--rm-fs-micro);font-weight:800;color:var(--rm-ink-faint)}
.teacherCredit{text-align:right;font-size:var(--rm-fs-micro);font-weight:800;color:var(--rm-text-mute);
  line-height:1.55}
.creditHeadline{font-size:13px;font-weight:900;color:var(--rm-ink)}
.creditSubtitle{color:var(--rm-text-mute)}
.creditScope{color:var(--rm-ink-faint)}

/* =======================================================================
   GAME MASTER VIEW
   ==================================================================== */
#operateScreen{display:none;grid-template-rows:auto minmax(0,1fr);gap:11px;
  padding:11px;height:calc(100vh - 62px)}
.opHeader{display:grid;grid-template-columns:minmax(0,420px) minmax(0,1fr);gap:11px}

/* invite board: a pinned-up poster, not an info box */
.codeBox{
  display:grid;grid-template-columns:minmax(0,1fr) auto;gap:13px;align-items:center;
  background:linear-gradient(180deg,#fff4dd,#f7e2bb 60%,#eccf9c);
  border:var(--rm-line);border-radius:var(--rm-r-panel);box-shadow:var(--rm-drop)}
.codeTextBlock{min-width:0;display:flex;flex-direction:column;gap:3px}
.inviteKicker{display:inline-flex;align-items:center;gap:6px;width:fit-content;padding:3px 11px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,#fff3c4,var(--rm-primary));
  font-size:var(--rm-fs-micro);font-weight:900;color:var(--rm-ink)}
.inviteKicker .ic{width:14px;height:14px}
.codeValue{
  font-size:clamp(40px,6.4vw,62px);font-weight:900;letter-spacing:9px;line-height:1.02;
  color:var(--rm-primary);
  text-shadow:-3px 0 var(--rm-ink),3px 0 var(--rm-ink),0 -3px var(--rm-ink),0 3px var(--rm-ink),
              -2px -2px var(--rm-ink),2px -2px var(--rm-ink),-2px 2px var(--rm-ink),2px 2px var(--rm-ink),
              0 8px 0 rgba(30,42,56,.3)}
.joinUrl{font-size:var(--rm-fs-mini);font-weight:900;color:var(--rm-wood-deep);word-break:break-all;
  padding:5px 9px;border:var(--rm-bw-s) dashed rgba(107,61,24,.42);border-radius:9px;
  background:rgba(255,255,255,.6)}
.accessActions{display:flex;gap:7px;flex-wrap:wrap;margin-top:4px}
.accessActions button{min-height:38px;padding:7px 13px;font-size:var(--rm-fs-micro)}
.qrPanel{flex:none;display:flex;flex-direction:column;align-items:center;gap:5px}
.joinQr{width:124px;height:124px;display:block;padding:7px;background:#fff;cursor:pointer;
  border:var(--rm-line);border-radius:14px;box-shadow:0 4px 0 rgba(107,61,24,.4)}
.joinQr:hover{transform:translateY(-3px) rotate(-2deg);box-shadow:0 8px 0 rgba(107,61,24,.4)}
.qrCaption{font-size:var(--rm-fs-micro);font-weight:900;color:var(--rm-wood-deep)}

.summaryPanel{display:flex;flex-direction:column;gap:9px;min-width:0}
.headerMeta{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
.miniCard{display:flex;flex-direction:column;gap:2px;padding:8px 11px;
  border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#fffdf7,var(--rm-paper));box-shadow:0 3px 0 rgba(30,42,56,.2)}
.miniCard .mini{font-size:var(--rm-fs-micro);color:var(--rm-text-mute)}
.miniCard strong{font-size:20px;font-weight:900;color:var(--rm-ink);line-height:1.1;
  font-variant-numeric:tabular-nums}
.miniCard.primary{background:linear-gradient(180deg,#fff3c4,var(--rm-primary));border-color:var(--rm-ink)}
.miniCard.pop strong{animation:rmNumberPop .34s var(--rm-ease-pop)}
.opButtons{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px}
.opButtons button{min-height:46px;padding:9px 10px;font-size:var(--rm-fs-mini);flex-direction:column;gap:3px}
.opButtons button .ic{width:18px;height:18px}
#startBtn{background:linear-gradient(180deg,var(--rm-secondary-light),var(--rm-secondary) 46%,var(--rm-secondary-dark));
  color:#0f2d12}
.ceremonyBtn{display:none!important}
.ceremonyBtn.show{display:inline-flex!important;
  background:linear-gradient(180deg,#fff3c4,var(--rm-primary) 50%,var(--rm-primary-dark));
  animation:rmNudge 1.5s ease-in-out infinite}
.opButtons.hasCeremony{grid-template-columns:repeat(7,minmax(0,1fr))}

.opMain{display:grid;grid-template-columns:300px minmax(0,1fr) 322px;gap:11px;min-height:0}
.col{display:flex;flex-direction:column;gap:9px;min-height:0;overflow:auto;padding-right:2px}
.centerCol{min-width:0;min-height:0;display:flex;align-items:center;justify-content:center}
.mapPanel{flex:0 1 auto;width:100%;max-height:100%;display:flex;flex-direction:column;
  min-width:0;min-height:0;padding:12px}
.treasureSummaryPanel{background:linear-gradient(180deg,#fff6e4,#f6e3be)}
.treasureSummaryPanel>.sectionTitle::before{background:var(--rm-wood)}
.aiReviewPanel{background:linear-gradient(180deg,#f2fbff,#dcf0ff)}
.aiReviewPanel>.sectionTitle::before{background:var(--rm-support)}
.aiReviewBox{display:grid;gap:7px;max-height:230px;overflow:auto;padding-right:3px}
.aiReviewSummary{display:flex;gap:5px;flex-wrap:wrap;margin-bottom:3px}
.aiPill{display:inline-flex;align-items:center;gap:4px;padding:4px 9px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);font-size:var(--rm-fs-micro);font-weight:900;
  background:#fff;color:var(--rm-ink)}
.aiPill.ok{background:linear-gradient(180deg,#e2f8d6,#bfeeaa);color:#1f5f17}
.aiPill.warn{background:linear-gradient(180deg,#fff1cc,#ffdf96);color:#7a5406}
.aiPill.bad{background:linear-gradient(180deg,#ffdfd7,#ffbdae);color:#8a2c16}
.aiReviewItem{padding:9px;border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#fffdf7,var(--rm-cream));box-shadow:0 2px 0 rgba(30,42,56,.14)}
.aiReviewItem b{display:block;font-size:13px;color:var(--rm-ink);margin-bottom:4px}
.aiStatus{display:inline-block;padding:3px 8px;margin-right:5px;border:1.6px solid var(--rm-ink);
  border-radius:var(--rm-r-chip);font-size:var(--rm-fs-micro);font-weight:900}
.aiStatus.ok{background:#bfeeaa;color:#1f5f17}
.aiStatus.warn{background:#ffdf96;color:#7a5406}
.aiStatus.bad{background:#ffbdae;color:#8a2c16}
.aiStatus.muted{background:#dfe6ee;color:var(--rm-ink-soft)}
.aiReviewWarning{padding:8px 10px;border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#fff1cc,#ffdf96);color:#6f4a05;font-weight:900;font-size:var(--rm-fs-mini)}
.aiReviewActions{display:flex;gap:8px;align-items:center;margin:8px 0 10px}
.aiReviewActions button{width:100%;min-height:40px;padding:8px 10px;font-size:var(--rm-fs-mini)}
#aiReviewBtn{background:linear-gradient(180deg,#eafaff,#bfe8ff 55%,#8ed3f6);color:var(--rm-support-dark)}
#roomBox .item{font-size:var(--rm-fs-mini)}

/* ---- waiting room: a line-up of characters, not a list of names -------- */
.rosterGrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(84px,1fr));gap:8px}
.rosterCard{
  position:relative;display:flex;flex-direction:column;align-items:center;gap:3px;
  padding:9px 6px 7px;
  border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#fffdf7,var(--rm-paper));
  box-shadow:0 3px 0 rgba(30,42,56,.18)}
.rosterCard.isReady{background:linear-gradient(180deg,#f1fde9,#d8f6c7);border-color:var(--rm-ink)}
.rosterCard.isPending{opacity:.72;border-style:dashed}
.rosterAvatar{width:42px;height:42px;display:block;filter:drop-shadow(0 4px 0 rgba(30,42,56,.17))}
.rosterCard.isReady .rosterAvatar{animation:rmFloat 2.8s ease-in-out infinite}
.rosterName{max-width:100%;font-size:var(--rm-fs-mini);font-weight:900;color:var(--rm-ink);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rosterState{font-size:10.5px;font-weight:900;color:var(--rm-text-mute);letter-spacing:-.3px}
.rosterCard.isReady .rosterState{color:var(--rm-secondary-dark)}
.rosterTeam{position:absolute;top:-6px;right:-5px;width:21px;height:21px;display:grid;place-content:center;
  border:var(--rm-line-s);border-radius:50%;font-size:10px;font-weight:900;color:#fff;
  text-shadow:0 1px 0 rgba(30,42,56,.5);box-shadow:0 2px 0 rgba(30,42,56,.24)}
.rosterTeam.team-A{background:var(--rm-team-a)}
.rosterTeam.team-B{background:var(--rm-team-b)}
.rosterTeam.team-C{background:var(--rm-team-c);color:#4a3a00;text-shadow:none}
.rosterTeam.team-D{background:var(--rm-team-d)}
.rosterTeam.team-E{background:var(--rm-team-e)}

/* a new arrival drops in and kicks up a little puff of dust */
.rosterCard.justJoined{animation:rmDropIn .42s var(--rm-ease-pop) both}
.rosterCard.justJoined .rosterAvatar{animation:rmLand .5s var(--rm-ease-pop) both}
.rosterPuff{position:absolute;left:50%;top:44px;width:46px;height:14px;margin-left:-23px;
  border-radius:50%;pointer-events:none;opacity:0;
  background:radial-gradient(ellipse,rgba(255,255,255,.95),rgba(214,173,98,.5) 55%,transparent 72%)}
.rosterCard.justJoined .rosterPuff{animation:rmPuff .5s ease-out .1s both}
.rosterCard.justJoined::after{
  content:"";position:absolute;left:50%;top:18px;width:54px;height:54px;margin-left:-27px;
  border:3px solid var(--rm-primary);border-radius:50%;pointer-events:none;opacity:0;
  animation:rmSparkRing .55s ease-out .08s both}
#logBox{max-height:220px;overflow:auto}

/* =======================================================================
   MODALS
   ==================================================================== */
.settingsTitle{display:flex;align-items:center;gap:9px;font-size:24px;color:var(--rm-ink)}
.settingsTitle .ic{width:27px;height:27px;color:var(--rm-support-dark)}
.settingsLead{margin-top:7px;font-size:var(--rm-fs-mini);font-weight:800;color:var(--rm-text-mute)}
.versionBadge{display:inline-flex;align-items:center;gap:6px;margin-top:11px;padding:5px 13px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,#fffdf6,var(--rm-paper-edge));
  font-size:var(--rm-fs-micro);font-weight:900;color:var(--rm-ink)}
.settingsGrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:15px}
.settingsSection{padding:14px;border:var(--rm-line-s);border-radius:var(--rm-r-panel);
  background:linear-gradient(180deg,#fffdf7,var(--rm-paper));box-shadow:0 3px 0 rgba(30,42,56,.16)}
.settingsSection.full{grid-column:1/-1}
.settingsSection h3{display:flex;align-items:center;gap:7px;font-size:15px;margin-bottom:10px;
  padding-bottom:8px;border-bottom:var(--rm-bw-s) dashed rgba(30,42,56,.24)}
.settingsSection h3 .ic{width:19px;height:19px;color:var(--rm-support-dark)}
.settingsSection label{display:block;margin:10px 0 4px}
.settingsStatus{padding:8px 11px;border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  font-size:var(--rm-fs-mini);font-weight:900;background:linear-gradient(180deg,#f2fbff,#dcf0ff);
  color:var(--rm-support-dark)}
.settingsStatus.ok{background:linear-gradient(180deg,#e2f8d6,#bfeeaa);color:#1f5f17}
.settingsStatus.warn{background:linear-gradient(180deg,#fff1cc,#ffdf96);color:#7a5406}
.apiKeyWrap,.modelSelectWrap{display:flex;gap:7px}
.apiKeyWrap button,.modelSelectWrap button{flex:none;min-height:46px;padding:9px 14px;font-size:var(--rm-fs-mini)}
.settingsNote{margin-top:7px;font-size:var(--rm-fs-micro);font-weight:800;color:var(--rm-text-mute);line-height:1.5}
.persistRow{display:flex!important;align-items:center;gap:8px;margin-top:11px;font-size:var(--rm-fs-mini)}
.persistRow input{flex:none}
.localOnlyHint{margin-top:7px;padding:7px 10px;border:var(--rm-bw-s) dashed rgba(30,42,56,.28);
  border-radius:9px;font-size:var(--rm-fs-micro);font-weight:800;color:var(--rm-text-mute)}
.settingsButtons{display:flex;gap:7px;flex-wrap:wrap;margin-top:11px}
.settingsButtons button{flex:1 1 auto;min-height:44px;padding:9px 13px;font-size:var(--rm-fs-mini)}
.diagGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px}
.diagItem{flex-direction:column;align-items:flex-start;gap:2px}
.diagItem span{font-size:var(--rm-fs-micro);color:var(--rm-text-mute)}
.diagItem strong{font-size:15px;color:var(--rm-ink)}

.qrModalTitle{display:flex;align-items:center;justify-content:center;gap:8px;font-size:20px;font-weight:900;
  color:var(--rm-ink)}
.qrModalCode{margin:9px 0;font-size:clamp(38px,8vw,60px);font-weight:900;letter-spacing:9px;
  color:var(--rm-primary);
  text-shadow:-3px 0 var(--rm-ink),3px 0 var(--rm-ink),0 -3px var(--rm-ink),0 3px var(--rm-ink),
              0 7px 0 rgba(30,42,56,.3)}
.qrModalImg{width:min(360px,74vw);height:auto;padding:12px;background:#fff;
  border:var(--rm-line);border-radius:18px;box-shadow:0 6px 0 rgba(30,42,56,.26)}
.qrModalUrl{margin-top:11px;font-size:var(--rm-fs-mini);font-weight:900;color:var(--rm-support-dark);
  word-break:break-all}
.qrModalHint{margin-top:7px;font-size:var(--rm-fs-micro);font-weight:800;color:var(--rm-text-mute)}

/* =======================================================================
   RESPONSIVE — teacher is PC-first but must survive a laptop or tablet
   ==================================================================== */
@media (max-width:1500px){
  .opMain{grid-template-columns:272px minmax(0,1fr) 294px}
  .teacherSettingsGrid{grid-template-columns:repeat(4,minmax(0,1fr))}
}
@media (max-width:1280px){
  .opHeader{grid-template-columns:1fr}
  .opButtons{grid-template-columns:repeat(4,minmax(0,1fr))}
  .opButtons.hasCeremony{grid-template-columns:repeat(4,minmax(0,1fr))}
  .createGrid{grid-template-columns:1fr}
  .teacherFooterRow{justify-content:center}
  .teacherFooterMeta{align-items:center}
  .teacherCredit{text-align:center}
}
@media (max-width:1180px){
  #operateScreen{height:auto;min-height:calc(100vh - 62px)}
  .opMain{grid-template-columns:1fr;overflow:visible}
  .col{overflow:visible}
  .centerCol{min-height:66vh}
  .rightCol{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr))}
  .rightCol .aiReviewPanel{grid-column:1/-1}
  .aiReviewBox{max-height:none}
  .settingsGrid{grid-template-columns:1fr}
}
@media (max-width:820px){
  .topbar{height:56px;padding:0 11px}
  #createScreen,#operateScreen{padding:9px}
  .createCard{padding:16px}
  .teacherSettingsGrid{grid-template-columns:repeat(2,minmax(0,1fr))}
  .teacherRoomMetaRow{grid-template-columns:1fr}
  .treasureTopRow,.treasureChoices,.treasureQuestionScoreRow{grid-template-columns:1fr}
  .headerMeta{grid-template-columns:repeat(2,minmax(0,1fr))}
  .opButtons,.opButtons.hasCeremony{grid-template-columns:repeat(2,minmax(0,1fr))}
  .codeBox{grid-template-columns:1fr;justify-items:center;text-align:center}
  .codeTextBlock{align-items:center}
  .rightCol{grid-template-columns:1fr}
}
"""


# ===========================================================================
#  CEREMONY (stand-alone teacher window)
# ===========================================================================

CEREMONY_CSS = """
body{min-height:100vh;padding-bottom:40px}
.topbar .title{flex:1;text-align:center;font-size:clamp(19px,3vw,27px);font-weight:900;
  letter-spacing:-1px;color:var(--rm-primary);
  text-shadow:-2px 0 var(--rm-wood-deep),2px 0 var(--rm-wood-deep),0 -2px var(--rm-wood-deep),
              0 2px var(--rm-wood-deep),0 4px 0 rgba(30,42,56,.35)}
.topbar .close{min-height:40px;padding:8px 18px;font-size:var(--rm-fs-mini);
  background:linear-gradient(180deg,#fff0ec,#ffb9a7 60%,var(--rm-accent));color:#5c1b0c}

.wrap{width:min(1220px,96vw);margin:18px auto 0;padding:24px;
  border:var(--rm-bw-l) solid var(--rm-ink);border-radius:var(--rm-r-stage);
  background:linear-gradient(180deg,#fffdf8,var(--rm-cream) 55%,var(--rm-paper));
  box-shadow:var(--rm-drop-lg);animation:rmRise .4s var(--rm-ease-out) both}
.head{text-align:center}
.kicker{display:inline-flex;align-items:center;gap:8px;padding:7px 18px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);
  background:linear-gradient(180deg,#fff3c4,var(--rm-primary));
  font-size:var(--rm-fs-mini);font-weight:900;letter-spacing:1.5px;color:var(--rm-ink);
  box-shadow:0 3px 0 rgba(30,42,56,.26)}
.kicker .ic{width:17px;height:17px}
.head h1{margin:12px 0 5px;font-size:clamp(32px,5.4vw,56px)}
.sub{font-size:var(--rm-fs-mini);font-weight:900;color:var(--rm-text-mute)}
.scoreRule{display:flex;align-items:center;justify-content:center;gap:9px;flex-wrap:wrap;
  margin:14px auto 0;padding:9px 16px;width:fit-content;max-width:100%;
  border:var(--rm-bw-s) dashed rgba(30,42,56,.32);border-radius:var(--rm-r-chip);
  background:rgba(255,255,255,.66);font-size:var(--rm-fs-mini);font-weight:900;color:var(--rm-ink-soft)}
.scoreRule .win{color:var(--rm-secondary-dark)}
.scoreRule .draw{color:var(--rm-support-dark)}
.scoreRule .lose{color:var(--rm-accent-dark)}

.banner{display:flex;align-items:center;gap:14px;margin:18px 0 13px;padding:16px;
  border:var(--rm-line);border-radius:var(--rm-r-panel);
  background:linear-gradient(180deg,#fff3c4,var(--rm-primary) 65%,var(--rm-primary-dark));
  box-shadow:var(--rm-drop)}
.bannerIcon{width:62px;height:62px;flex:none;display:grid;place-content:center;
  border:var(--rm-line-s);border-radius:18px;background:rgba(255,255,255,.7)}
.bannerIcon .ic{width:36px;height:36px;color:var(--rm-wood-deep)}
.banner strong{display:block;font-size:26px;color:var(--rm-ink);line-height:1.15}
.banner .mini{color:#7a5a06}
.banner>div:last-child>span:last-child{font-size:var(--rm-fs-mini);font-weight:900;color:#6b4e06}

.grid{display:grid;grid-template-columns:minmax(0,1.28fr) minmax(320px,.72fr);gap:13px}
.panel h2{display:flex;align-items:center;gap:8px;margin:0 0 12px;font-size:18px;color:var(--rm-ink);
  padding-bottom:9px;border-bottom:var(--rm-bw-s) dashed rgba(30,42,56,.26)}
.panel h2 .ic{width:21px;height:21px;color:var(--rm-primary-dark)}

/* the stage */
.podium{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;align-items:end;padding:26px 4px 0;
  margin-bottom:16px;border-bottom:var(--rm-bw-l) solid var(--rm-ink);border-radius:0 0 6px 6px}
.podiumItem{position:relative;display:flex;flex-direction:column;align-items:center;gap:5px;text-align:center}
.spotlight{position:absolute;left:50%;bottom:0;width:132px;height:190px;transform:translateX(-50%);
  pointer-events:none;clip-path:polygon(38% 0,62% 0,100% 100%,0 100%);
  background:linear-gradient(180deg,rgba(255,236,160,.8),rgba(255,236,160,0));
  animation:rmSpotlight 3s ease-in-out infinite}
.avatar{width:72px;height:72px;object-fit:contain;filter:drop-shadow(0 7px 0 rgba(30,42,56,.22));
  animation:rmFloat 3.6s ease-in-out infinite;position:relative}
.rank2 .avatar{animation-delay:-1.2s}
.rank3 .avatar{animation-delay:-2.4s}
.rankBadge{display:inline-flex;align-items:center;gap:5px;padding:4px 11px;
  border:var(--rm-line-s);border-radius:var(--rm-r-chip);font-size:var(--rm-fs-micro);font-weight:900;
  background:linear-gradient(180deg,#fff,#e6eef7);color:var(--rm-ink);box-shadow:0 2px 0 rgba(30,42,56,.24)}
.rankBadge .ic{width:14px;height:14px}
.rank1 .rankBadge{background:linear-gradient(180deg,#fff3c4,var(--rm-primary));color:#5a3d00}
.rank3 .rankBadge{background:linear-gradient(180deg,#ffe9cf,#f0bd86)}
.name{display:block;max-width:100%;font-size:19px;font-weight:900;color:var(--rm-ink);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.meta{font-size:var(--rm-fs-micro);font-weight:800;color:var(--rm-text-mute);line-height:1.4}
.score{font-size:23px;font-weight:900;color:var(--rm-primary-dark);font-variant-numeric:tabular-nums}
.base{width:100%;margin-top:6px;display:grid;place-content:center;
  font-size:30px;font-weight:900;color:#fff8e6;text-shadow:0 2px 0 rgba(30,42,56,.5);
  border:var(--rm-line);border-bottom:0;border-radius:10px 10px 0 0;
  background:linear-gradient(180deg,var(--rm-wood),var(--rm-wood-dark));
  box-shadow:inset 0 3px 0 rgba(255,255,255,.24)}
.rank1 .base{height:108px;background:linear-gradient(180deg,#ffd45e,var(--rm-primary-dark))}
.rank2 .base{height:78px;background:linear-gradient(180deg,#dde7f1,#9bb0c6)}
.rank3 .base{height:60px;background:linear-gradient(180deg,#f3c592,#c98a4d)}
.winnerCrown{position:absolute;left:50%;top:-24px;z-index:3;transform:translate(-50%,0) rotate(-7deg);
  pointer-events:none;animation:rmCrownFloat 1.9s ease-in-out infinite}
.winnerCrown .ic{width:40px;height:40px;color:var(--rm-primary);
  filter:drop-shadow(0 3px 0 rgba(30,42,56,.4))}
.confetti{position:absolute;left:50%;top:-10px;width:230px;height:200px;transform:translateX(-50%);
  pointer-events:none;overflow:hidden}
.confetti i{position:absolute;top:0;width:9px;height:13px;border-radius:2px;opacity:0;
  animation:rmConfetti 2.8s linear infinite}
.confetti i:nth-child(1){left:8%;background:var(--rm-primary);--cx:14px;--cr:300deg}
.confetti i:nth-child(2){left:20%;background:var(--rm-accent);--cx:-18px;--cr:-280deg;animation-delay:.3s}
.confetti i:nth-child(3){left:32%;background:var(--rm-secondary);--cx:20px;--cr:220deg;animation-delay:.6s}
.confetti i:nth-child(4){left:46%;background:var(--rm-support);--cx:-12px;--cr:-260deg;animation-delay:.9s}
.confetti i:nth-child(5){left:60%;background:var(--rm-primary-light);--cx:16px;--cr:320deg;animation-delay:1.2s}
.confetti i:nth-child(6){left:72%;background:var(--rm-accent-light);--cx:-20px;--cr:-300deg;animation-delay:1.5s}
.confetti i:nth-child(7){left:84%;background:var(--rm-secondary-light);--cx:12px;--cr:240deg;animation-delay:1.8s}
.confetti i:nth-child(8){left:94%;background:var(--rm-support-light);--cx:-14px;--cr:-220deg;animation-delay:2.1s}

.list{display:grid;gap:6px;max-height:360px;overflow:auto;padding-right:3px}
.item strong{color:var(--rm-primary-dark)}
.wdl{display:inline-flex;align-items:center;gap:4px;margin-left:4px}
.wdl b{display:inline-grid;place-content:center;min-width:23px;height:20px;padding:0 4px;
  border:1.6px solid var(--rm-ink);border-radius:6px;font-size:var(--rm-fs-micro);font-weight:900}
.wdl .w{background:#d6f5c8;color:#1f5f17}
.wdl .d{background:#d8ecff;color:#15486e}
.wdl .l{background:#ffd9d0;color:#8a2c16}
.mvp{display:grid;gap:8px}
.mvpCard{display:flex;align-items:center;gap:11px;padding:11px;
  border:var(--rm-line-s);border-radius:var(--rm-r-tile);
  background:linear-gradient(180deg,#fffdf7,var(--rm-paper));box-shadow:0 3px 0 rgba(30,42,56,.18)}
.mvpIcon{width:44px;height:44px;flex:none;display:grid;place-content:center;
  border:var(--rm-line-s);border-radius:13px;background:linear-gradient(180deg,#fff3c4,var(--rm-primary))}
.mvpIcon .ic{width:24px;height:24px;color:var(--rm-wood-deep)}
.mvpCard b{font-size:16px;color:var(--rm-ink)}
.log{display:grid;gap:5px;max-height:200px;overflow:auto;padding-right:3px}
.foot{display:flex;justify-content:center;margin-top:18px}
.home{min-width:200px;min-height:54px;font-size:16px}

@media (max-width:900px){
  .grid{grid-template-columns:1fr}
  .wrap{padding:16px;margin-top:11px}
  .avatar{width:56px;height:56px}
  .name{font-size:15px}
  .score{font-size:18px}
  .rank1 .base{height:80px}.rank2 .base{height:60px}.rank3 .base{height:48px}
  .banner strong{font-size:20px}
  .meta{display:none}
}
"""


# ===========================================================================
#  SHARED CANVAS WORLD PAINTER
# ===========================================================================
#  Pure presentation.  It never decides where a player may stand: walls,
#  positions, collisions and chest placement all arrive from the server
#  exactly as before.  The painter only turns those numbers into a world.
#
#  Walkable ground is always flat (grass, path, flowers, pebbles) and every
#  blocking object is a tall, ink-outlined solid that casts a shadow, so the
#  difference is readable at a glance from the back of a classroom.
# ===========================================================================

WORLD_CANVAS_JS = r"""
window.RemapWorld=(function(){
  'use strict';

  var FONT="'Pretendard','Noto Sans KR','Apple SD Gothic Neo','Malgun Gothic',sans-serif";

  /* ---- deterministic noise: the same map always grows the same flowers -- */
  function hash2(x,y){
    var n=Math.sin(x*127.1+y*311.7)*43758.5453123;
    return n-Math.floor(n);
  }

  var SHORE=17;            /* players are clamped 16px from the edge        */
  var groundCache=null;    /* offscreen canvas with every static element    */
  var groundKey='';
  var gait={};             /* per-player walk animation state               */

  /* ===================================================================
     STATIC SCENERY
     =================================================================== */

  function roundRect(c,x,y,w,h,r){
    r=Math.min(r,w/2,h/2);
    c.beginPath();
    c.moveTo(x+r,y);
    c.arcTo(x+w,y,x+w,y+h,r);
    c.arcTo(x+w,y+h,x,y+h,r);
    c.arcTo(x,y+h,x,y,r);
    c.arcTo(x,y,x+w,y,r);
    c.closePath();
  }

  function paintWater(c,w,h,t){
    /* the island floats on water; the outer band is unreachable by design
       because the server clamps every player 16px away from the edge */
    c.fillStyle='#3fbfe2';
    c.fillRect(0,0,w,h);
    c.strokeStyle='rgba(255,255,255,.6)';
    c.lineWidth=2;
    c.lineCap='round';
    for(var i=0;i<34;i++){
      var wx=hash2(i,7)*w, wy=hash2(i,13)*h;
      var edge=Math.min(wx,wy,w-wx,h-wy);
      if(edge>SHORE) continue;
      c.beginPath();
      c.moveTo(wx-5,wy);
      c.quadraticCurveTo(wx-2.5,wy-2,wx,wy);
      c.quadraticCurveTo(wx+2.5,wy+2,wx+5,wy);
      c.stroke();
    }
  }

  function paintGrass(c,x,y,w,h,maze){
    /* the two map types get their own mood: the open square is a sunny
       meadow, the maze a cooler clipped-hedge garden */
    c.fillStyle=maze?'#6fbb46':'#7cc44a';
    c.fillRect(x,y,w,h);
    /* a very low contrast checker gives the ground some texture without
       ever looking like a spreadsheet grid */
    var tile=52;
    c.fillStyle='rgba(255,255,255,.055)';
    for(var gy=0;gy<Math.ceil(h/tile);gy++){
      for(var gx=0;gx<Math.ceil(w/tile);gx++){
        if((gx+gy)%2) continue;
        c.fillRect(x+gx*tile,y+gy*tile,tile,tile);
      }
    }
    /* soft lighter meadow patches */
    for(var i=0;i<(maze?6:11);i++){
      var px=x+hash2(i,31)*w, py=y+hash2(i,47)*h;
      var pr=26+hash2(i,59)*54;
      var g=c.createRadialGradient(px,py,0,px,py,pr);
      g.addColorStop(0,maze?'rgba(150,212,96,.34)':'rgba(170,224,110,.46)');
      g.addColorStop(1,'rgba(170,224,110,0)');
      c.fillStyle=g;
      c.beginPath(); c.arc(px,py,pr,0,Math.PI*2); c.fill();
    }
  }

  /* An open square has no hedges to look at, so it gets a stone plaza with
     a flower ring at its heart. Flat paving only - still walkable. */
  function paintPlaza(c,w,h){
    var cx=SHORE+(w-SHORE*2)*0.5, cy=SHORE+(h-SHORE*2)*0.46;
    var r=Math.max(52,Math.min(w,h)*0.17);
    c.save();
    c.translate(cx,cy);
    c.fillStyle='#ecdcb4';
    c.beginPath(); c.ellipse(0,0,r,r*0.74,0,0,Math.PI*2); c.fill();
    c.strokeStyle='rgba(141,85,38,.42)'; c.lineWidth=2.6; c.stroke();
    c.fillStyle='rgba(255,255,255,.5)';
    c.beginPath(); c.ellipse(0,0,r*0.66,r*0.49,0,0,Math.PI*2); c.fill();
    c.strokeStyle='rgba(141,85,38,.3)'; c.lineWidth=2; c.stroke();
    /* paving joints */
    c.strokeStyle='rgba(141,85,38,.22)'; c.lineWidth=1.6;
    for(var i=0;i<10;i++){
      var a=(Math.PI*2/10)*i;
      c.beginPath();
      c.moveTo(Math.cos(a)*r*0.66,Math.sin(a)*r*0.49);
      c.lineTo(Math.cos(a)*r,Math.sin(a)*r*0.74);
      c.stroke();
    }
    /* a ring of flowers around the rim */
    var petals=['#ff8aa8','#ffd94a','#fff1f4','#b7f0ff','#ff9f68'];
    for(var k=0;k<14;k++){
      var ang=(Math.PI*2/14)*k+0.2;
      var fx=Math.cos(ang)*r*0.87, fy=Math.sin(ang)*r*0.645;
      c.fillStyle=petals[k%petals.length];
      for(var q=0;q<5;q++){
        var pa=(Math.PI*2/5)*q;
        c.beginPath(); c.arc(fx+Math.cos(pa)*2.7,fy+Math.sin(pa)*2.7,2.1,0,Math.PI*2); c.fill();
      }
      c.fillStyle='#f2a93b';
      c.beginPath(); c.arc(fx,fy,1.5,0,Math.PI*2); c.fill();
    }
    c.restore();
  }

  function paintPath(c,w,h){
    /* a sandy walking path looping through the meadow - purely decorative,
       the whole meadow is walkable */
    c.save();
    c.lineCap='round';
    c.strokeStyle='#efd49a';
    c.lineWidth=Math.max(34,Math.min(w,h)*0.075);
    c.beginPath();
    c.moveTo(w*0.10,h*0.78);
    c.bezierCurveTo(w*0.30,h*0.60,w*0.22,h*0.30,w*0.46,h*0.24);
    c.bezierCurveTo(w*0.70,h*0.18,w*0.72,h*0.56,w*0.90,h*0.66);
    c.stroke();
    c.strokeStyle='rgba(214,173,98,.55)';
    c.lineWidth=Math.max(34,Math.min(w,h)*0.075)-9;
    c.setLineDash([2,16]);
    c.stroke();
    c.setLineDash([]);
    c.restore();
  }

  function paintShore(c,w,h,maze){
    var sand=6;                 /* water rim, then beach, then meadow      */
    /* beach */
    c.save();
    roundRect(c,sand,sand,w-sand*2,h-sand*2,22);
    c.clip();
    c.fillStyle='#f3dca6';
    c.fillRect(0,0,w,h);
    /* a few shells and pebbles on the sand */
    for(var i=0;i<40;i++){
      var sx=hash2(i,601)*w, sy=hash2(i,701)*h;
      if(Math.min(sx,sy,w-sx,h-sy)>SHORE) continue;
      c.fillStyle=hash2(i,801)>0.5?'rgba(255,255,255,.55)':'rgba(214,173,98,.7)';
      c.beginPath(); c.ellipse(sx,sy,2.6,1.9,hash2(i,901)*3,0,Math.PI*2); c.fill();
    }
    c.restore();

    /* meadow */
    c.save();
    roundRect(c,SHORE,SHORE,w-SHORE*2,h-SHORE*2,16);
    c.clip();
    paintGrass(c,0,0,w,h,maze);
    paintPath(c,w,h);
    if(!maze) paintPlaza(c,w,h);
    paintDecor(c,w,h,maze);
    c.restore();

    /* grass lip, beach outline, island outline */
    c.lineJoin='round';
    c.strokeStyle='#3a7623'; c.lineWidth=4;
    roundRect(c,SHORE,SHORE,w-SHORE*2,h-SHORE*2,16); c.stroke();
    c.strokeStyle='rgba(141,85,38,.5)'; c.lineWidth=2.5;
    roundRect(c,sand,sand,w-sand*2,h-sand*2,22); c.stroke();
    c.strokeStyle='#1e2a38'; c.lineWidth=4;
    roundRect(c,2,2,w-4,h-4,26); c.stroke();
  }

  /* A picnic mat, a flower bed and stepping stones: all painted flat on the
     grass, so they decorate the meadow without ever reading as an obstacle. */
  function paintFlatProps(c,w,h){
    var iw=w-SHORE*2, ih=h-SHORE*2;

    /* picnic mat */
    var mx=SHORE+iw*0.17, my=SHORE+ih*0.74, ms=Math.max(46,Math.min(iw,ih)*0.13);
    c.save();
    c.translate(mx,my); c.rotate(-0.12);
    c.fillStyle='#f2f7fb';
    roundRect(c,-ms/2,-ms/2,ms,ms,7); c.fill();
    c.save();
    roundRect(c,-ms/2,-ms/2,ms,ms,7); c.clip();
    c.fillStyle='rgba(255,138,118,.55)';
    var cell=ms/4;
    for(var r=0;r<4;r++) for(var q=0;q<4;q++) if((r+q)%2) c.fillRect(-ms/2+q*cell,-ms/2+r*cell,cell,cell);
    c.restore();
    c.strokeStyle='rgba(30,42,56,.42)'; c.lineWidth=2.2;
    roundRect(c,-ms/2,-ms/2,ms,ms,7); c.stroke();
    c.restore();

    /* flower bed */
    var fx=SHORE+iw*0.80, fy=SHORE+ih*0.24, fr=Math.max(26,Math.min(iw,ih)*0.075);
    c.save(); c.translate(fx,fy);
    c.fillStyle='#e7c38a';
    c.beginPath(); c.ellipse(0,0,fr,fr*0.72,0,0,Math.PI*2); c.fill();
    c.strokeStyle='rgba(141,85,38,.55)'; c.lineWidth=2.4; c.stroke();
    var petals=['#ff8aa8','#ffd94a','#fff1f4','#b7f0ff','#ff9f68'];
    for(var i=0;i<13;i++){
      var a=(Math.PI*2/13)*i+hash2(i,11);
      var rr=fr*(0.25+hash2(i,23)*0.6);
      var px=Math.cos(a)*rr, py=Math.sin(a)*rr*0.72;
      c.fillStyle=petals[i%petals.length];
      for(var q2=0;q2<5;q2++){
        var pa=(Math.PI*2/5)*q2;
        c.beginPath(); c.arc(px+Math.cos(pa)*2.9,py+Math.sin(pa)*2.9,2.2,0,Math.PI*2); c.fill();
      }
      c.fillStyle='#f2a93b';
      c.beginPath(); c.arc(px,py,1.6,0,Math.PI*2); c.fill();
    }
    c.restore();

    /* stepping stones tracing the path */
    var pts=[[0.14,0.74],[0.22,0.64],[0.29,0.52],[0.38,0.37],[0.50,0.28],[0.62,0.29],[0.70,0.40],[0.78,0.53],[0.86,0.62]];
    pts.forEach(function(pt,i){
      var sx=SHORE+iw*pt[0], sy=SHORE+ih*pt[1];
      c.save(); c.translate(sx,sy); c.rotate(hash2(i,97)*2);
      c.fillStyle='rgba(236,222,196,.95)';
      c.beginPath(); c.ellipse(0,0,9,6.6,0,0,Math.PI*2); c.fill();
      c.strokeStyle='rgba(141,85,38,.42)'; c.lineWidth=1.8; c.stroke();
      c.fillStyle='rgba(255,255,255,.5)';
      c.beginPath(); c.ellipse(-2,-1.8,4,2.4,0,0,Math.PI*2); c.fill();
      c.restore();
    });
  }

  function paintDecor(c,w,h,maze){
    /* flat ground dressing only: nothing here ever blocks movement */
    paintFlatProps(c,w,h);
    var count=Math.round((w*h)/(maze?6400:4400));
    for(var i=0;i<count;i++){
      var x=SHORE+8+hash2(i,101)*(w-SHORE*2-16);
      var y=SHORE+8+hash2(i,211)*(h-SHORE*2-16);
      var kind=hash2(i,307);
      if(kind<0.40){                                  /* grass tuft        */
        c.strokeStyle='rgba(58,118,35,.62)';
        c.lineWidth=2.2; c.lineCap='round';
        c.beginPath();
        c.moveTo(x-4,y+3); c.quadraticCurveTo(x-4,y-2,x-6,y-5);
        c.moveTo(x,y+3);   c.quadraticCurveTo(x,y-4,x+1,y-8);
        c.moveTo(x+4,y+3); c.quadraticCurveTo(x+4,y-2,x+6,y-5);
        c.stroke();
      }else if(kind<0.70){                            /* little flower     */
        var petal=['#ffd94a','#ff8aa8','#fff1f4','#b7f0ff'][Math.floor(hash2(i,401)*4)];
        c.fillStyle=petal;
        for(var p=0;p<5;p++){
          var a=(Math.PI*2/5)*p;
          c.beginPath(); c.arc(x+Math.cos(a)*3.1,y+Math.sin(a)*3.1,2.3,0,Math.PI*2); c.fill();
        }
        c.fillStyle='#f2a93b';
        c.beginPath(); c.arc(x,y,1.7,0,Math.PI*2); c.fill();
      }else if(kind<0.86){                            /* pebble            */
        c.fillStyle='rgba(255,255,255,.52)';
        c.beginPath(); c.ellipse(x,y,3.6,2.6,hash2(i,503)*3,0,Math.PI*2); c.fill();
        c.strokeStyle='rgba(30,42,56,.20)'; c.lineWidth=1.2; c.stroke();
      }else{                                          /* clover            */
        c.fillStyle='rgba(74,160,52,.55)';
        for(var q=0;q<3;q++){
          var ca=(Math.PI*2/3)*q-Math.PI/2;
          c.beginPath(); c.arc(x+Math.cos(ca)*2.6,y+Math.sin(ca)*2.6,2.2,0,Math.PI*2); c.fill();
        }
      }
    }
  }

  /* a blocking hedge block: tall, outlined, casts a shadow */
  function paintWall(c,wl){
    var r=Math.min(13,Math.min(wl.w,wl.h)*0.26);
    c.save();
    /* cast shadow on the ground */
    c.fillStyle='rgba(30,42,56,.24)';
    roundRect(c,wl.x+3,wl.y+7,wl.w,wl.h,r);
    c.fill();
    /* body */
    var g=c.createLinearGradient(wl.x,wl.y,wl.x,wl.y+wl.h);
    g.addColorStop(0,'#6cc247');
    g.addColorStop(.52,'#4da32f');
    g.addColorStop(1,'#2f7a1d');
    c.fillStyle=g;
    roundRect(c,wl.x,wl.y,wl.w,wl.h,r);
    c.fill();
    /* leafy crown */
    c.fillStyle='rgba(154,221,106,.85)';
    var bumps=Math.max(3,Math.round(wl.w/11));
    for(var i=0;i<bumps;i++){
      var bx=wl.x+(wl.w/bumps)*(i+0.5);
      c.beginPath(); c.arc(bx,wl.y+4.5,wl.w/bumps*0.62,0,Math.PI*2); c.fill();
    }
    /* a couple of berries so each block has a little personality */
    for(var b=0;b<3;b++){
      var hx=wl.x+6+hash2(wl.x+b,wl.y)*(wl.w-12);
      var hy=wl.y+11+hash2(wl.y+b,wl.x)*(wl.h-18);
      c.fillStyle=b%2?'rgba(255,120,90,.8)':'rgba(255,220,120,.75)';
      c.beginPath(); c.arc(hx,hy,2.1,0,Math.PI*2); c.fill();
    }
    /* ink outline last so the silhouette always reads */
    c.lineJoin='round';
    c.strokeStyle='#1e2a38';
    c.lineWidth=3;
    roundRect(c,wl.x,wl.y,wl.w,wl.h,r);
    c.stroke();
    c.restore();
  }

  function buildGround(w,h,walls,hasMaze){
    var off=document.createElement('canvas');
    off.width=w; off.height=h;
    var c=off.getContext('2d');
    paintWater(c,w,h,0);
    paintShore(c,w,h,hasMaze);
    if(hasMaze){
      var sorted=(walls||[]).slice().sort(function(a,b){return (a.y+a.h)-(b.y+b.h);});
      for(var i=0;i<sorted.length;i++) paintWall(c,sorted[i]);
    }
    return off;
  }

  /* The cached ground is static, so the only live water motion is a thin
     foam line that breathes along the island rim. */
  function paintShoreFoam(c,w,h,t){
    var sand=6, r=24;
    c.save();
    c.lineCap='round';
    for(var k=0;k<2;k++){
      var phase=t/1400+k*1.7;
      c.globalAlpha=0.30+Math.sin(phase)*0.16;
      c.strokeStyle='#ffffff';
      c.lineWidth=2.4-k*0.8;
      var inset=sand-1.4+k*1.9+Math.sin(phase)*1.1;
      roundRect(c,inset,inset,w-inset*2,h-inset*2,r);
      c.stroke();
    }
    c.restore();
  }

  function ensureGround(w,h,walls,bgKey){
    var key=w+'x'+h+'|'+bgKey+'|'+JSON.stringify(walls||[]);
    if(groundKey!==key||!groundCache){
      groundCache=buildGround(w,h,walls,(walls||[]).length>0);
      groundKey=key;
    }
    return groundCache;
  }

  /* ===================================================================
     MOVING PARTS
     =================================================================== */

  /* A four-point sparkle, the one twinkle shape used across the world. */
  function sparkle(c,x,y,r,alpha){
    c.save();
    c.globalAlpha=alpha;
    c.fillStyle='#fff6c9';
    c.beginPath();
    c.moveTo(x,y-r);
    c.quadraticCurveTo(x+r*0.22,y-r*0.22,x+r,y);
    c.quadraticCurveTo(x+r*0.22,y+r*0.22,x,y+r);
    c.quadraticCurveTo(x-r*0.22,y+r*0.22,x-r,y);
    c.quadraticCurveTo(x-r*0.22,y-r*0.22,x,y-r);
    c.closePath();
    c.fill();
    c.restore();
  }

  /* The treasure chest.
     Closed and glowing while it still holds a question; tipped open and
     drained of colour once this student has answered it, so one glance at
     the map says which chests are still worth walking to.
     The lid is drawn before the box so an open lid sits behind it, and it is
     lifted and foreshortened rather than rotated, because a flat 2D rotate
     makes a lid swing round like a propeller. */
  function paintChest(c,ch,solved,t){
    var x=Number(ch.x||0), y=Number(ch.y||0);
    if(!x||!y) return;

    var pulse=(Math.sin(t/520+x*0.07)+1)/2;          /* 0..1 breathing      */
    var bob=solved?0:(-1.8+pulse*3.6)*0.5;
    var open=solved?1:0;

    var wood      = solved?'#a7b1bd':'#c07a3e';
    var woodDark  = solved?'#7c8898':'#8d5526';
    var woodLight = solved?'#ccd4de':'#dba063';
    var gold      = solved?'#e8edf2':'#f7c948';
    var goldDark  = solved?'#b2bcc7':'#c8921c';
    var inner     = solved?'#4e5a67':'#5b3214';
    var INK='#1e2a38';

    c.save();
    c.translate(x,y+bob);
    c.lineJoin='round';

    /* ground shadow stays put while the chest breathes */
    c.fillStyle='rgba(30,42,56,'+(solved?0.16:0.26)+')';
    c.beginPath(); c.ellipse(0,16-bob,17,5.2,0,0,Math.PI*2); c.fill();

    /* a warm halo makes an unopened chest findable on a busy map */
    if(!solved){
      var halo=c.createRadialGradient(0,4,2,0,4,30);
      halo.addColorStop(0,'rgba(255,214,110,'+(0.34+pulse*0.22)+')');
      halo.addColorStop(1,'rgba(255,214,110,0)');
      c.fillStyle=halo;
      c.beginPath(); c.arc(0,4,30,0,Math.PI*2); c.fill();
    }
    if(solved) c.globalAlpha=0.78;

    /* ---- lid (behind the box once it is open) -------------------------- */
    c.save();
    c.translate(0,-1-open*4.5);
    c.scale(1,1-open*0.52);
    c.fillStyle=woodLight;
    roundRect(c,-16,-12,32,13,6); c.fill();
    c.fillStyle=wood;                                  /* lower half        */
    roundRect(c,-16,-5,32,6,3); c.fill();
    c.fillStyle=gold;                                  /* straps            */
    c.fillRect(-10.5,-12,4,13);
    c.fillRect(6.5,-12,4,13);
    c.fillStyle=goldDark;                              /* front rim         */
    roundRect(c,-16,-3.6,32,3.6,2); c.fill();
    c.strokeStyle=INK; c.lineWidth=2.6;
    roundRect(c,-16,-12,32,13,6); c.stroke();
    c.restore();

    /* ---- the box ------------------------------------------------------- */
    c.fillStyle=wood;
    roundRect(c,-15,-1,30,17,5); c.fill();
    c.fillStyle=woodDark;                              /* bottom band       */
    roundRect(c,-15,8,30,8,5); c.fill();
    if(!open){
      c.fillStyle=woodLight;                           /* front highlight   */
      roundRect(c,-12.5,1,25,4.5,2.2); c.fill();
    }
    c.fillStyle=gold;                                  /* straps            */
    c.fillRect(-10.5,open?6:-1,4,open?10:17);
    c.fillRect(6.5,open?6:-1,4,open?10:17);
    c.fillStyle=goldDark;
    c.fillRect(-10.5,12,4,4);
    c.fillRect(6.5,12,4,4);
    c.strokeStyle=INK; c.lineWidth=2.6;
    roundRect(c,-15,-1,30,17,5); c.stroke();

    /* the opening: a dark well sunk into the top of an emptied chest */
    if(open){
      c.fillStyle=inner;
      roundRect(c,-12,-0.5,24,6.5,3); c.fill();
      c.strokeStyle=INK; c.lineWidth=2.2;
      roundRect(c,-12,-0.5,24,6.5,3); c.stroke();
      c.fillStyle='rgba(255,255,255,.22)';
      roundRect(c,-10,0.6,20,1.8,1); c.fill();
    }

    /* ---- clasp plate: the number, or a tick once it is done ------------ */
    c.fillStyle=gold;
    c.beginPath(); c.arc(0,open?10.4:7.5,open?5.2:6.4,0,Math.PI*2); c.fill();
    c.strokeStyle=INK; c.lineWidth=2.4; c.stroke();
    if(solved){
      c.strokeStyle=INK; c.lineWidth=2.4; c.lineCap='round';
      c.beginPath(); c.moveTo(-2.6,10.3); c.lineTo(-0.7,12.3); c.lineTo(2.8,8.2); c.stroke();
    }else{
      c.fillStyle=INK;
      c.font='900 10px '+FONT;
      c.textAlign='center'; c.textBaseline='middle';
      c.fillText(String(ch.index||''),0,8.1);
    }

    /* ---- twinkles above an unopened chest ------------------------------ */
    if(!solved){
      var ph=t/600+x*0.05;
      sparkle(c,13,-16+Math.sin(ph)*1.6,3.4+Math.sin(ph)*1.1,0.55+Math.sin(ph)*0.35);
      sparkle(c,-14,-10+Math.sin(ph+2.1)*1.6,2.6+Math.sin(ph+2.1)*0.8,0.45+Math.sin(ph+2.1)*0.35);
      sparkle(c,2,-22+Math.sin(ph+4.0)*1.4,2.2+Math.sin(ph+4.0)*0.7,0.40+Math.sin(ph+4.0)*0.30);
    }
    c.restore();
  }

  function nameplate(c,x,y,text,highlight){
    c.save();
    c.font='900 12px '+FONT;
    c.textAlign='center';
    c.textBaseline='middle';
    var tw=Math.min(c.measureText(text).width,120);
    var pw=tw+14, ph=18;
    roundRect(c,x-pw/2,y-ph/2,pw,ph,7);
    c.fillStyle=highlight?'#ffc63c':'rgba(255,253,246,.95)';
    c.fill();
    c.lineWidth=2.2; c.strokeStyle='#1e2a38'; c.stroke();
    c.fillStyle='#1e2a38';
    c.fillText(text,x,y+0.6);
    c.restore();
  }

  /* walk bounce + squash: driven only by how far the sprite actually moved,
     so it stays in sync with whatever the server reports */
  function updateGait(p,t){
    var g=gait[p.id];
    if(!g){ g={x:p.x,y:p.y,phase:0,speed:0}; gait[p.id]=g; }
    var dx=p.x-g.x, dy=p.y-g.y;
    var moved=Math.hypot(dx,dy);
    g.x=p.x; g.y=p.y;
    g.speed=g.speed*0.78+Math.min(moved,9)*0.22;
    g.phase+=moved*0.26;
    /* smoothed heading, so the body leans the way it is actually walking */
    g.vx=(g.vx||0)*0.76+Math.max(-9,Math.min(9,dx))*0.24;
    g.vy=(g.vy||0)*0.76+Math.max(-9,Math.min(9,dy))*0.24;
    g.t=t;
    return g;
  }

  function paintPlayer(c,p,opts){
    opts=opts||{};
    var size=30;
    var g=updateGait(p,opts.time||0);
    var active=g.speed>0.22&&p.state!=='battling';
    var hop=active?Math.abs(Math.sin(g.phase))*4.2:0;
    var squash=active?1+Math.cos(g.phase*2)*0.06:1;
    var stretch=active?1-Math.cos(g.phase*2)*0.06:1;
    /* lean into the direction of travel; the server's own `direction` field
       settles it when the sprite is momentarily between updates */
    var lean=Math.max(-0.17,Math.min(0.17,(g.vx||0)*0.022));
    if(active&&Math.abs(lean)<0.03){
      if(p.direction==='left')lean=-0.05;
      else if(p.direction==='right')lean=0.05;
    }
    if(active&&(p.direction==='up'||p.direction==='down')&&Math.abs(g.vx||0)<0.8){
      stretch*=(p.direction==='up'?1.05:0.96);
    }
    var dim=(p.connected===false)?0.34:(p.state==='battling'?0.5:1);

    c.save();
    /* ground shadow stays on the floor while the body hops */
    c.globalAlpha=dim*(0.26-hop*0.022);
    c.fillStyle='#1e2a38';
    c.beginPath();
    c.ellipse(p.x+(g.vx||0)*0.35,p.y+size/2-1,(size/2)*0.78*(1-hop*0.018),4.4*(1-hop*0.03),0,0,Math.PI*2);
    c.fill();
    c.globalAlpha=1;

    /* "this is you" marker: a soft ring on the grass plus a bobbing pointer */
    if(opts.isMe){
      c.save();
      c.globalAlpha=0.9;
      c.strokeStyle='rgba(255,198,60,.95)';
      c.lineWidth=3.4;
      c.beginPath(); c.ellipse(p.x,p.y+size/2-1,size*0.62,size*0.26,0,0,Math.PI*2); c.stroke();
      c.strokeStyle='rgba(30,42,56,.65)';
      c.lineWidth=1.3;
      c.stroke();
      c.restore();
    }

    c.save();
    c.globalAlpha=dim;
    c.translate(p.x,p.y-hop);
    c.rotate(lean);
    c.scale(squash,stretch);
    var mascot=opts.mascot;
    if(mascot&&mascot.complete&&mascot.naturalWidth>0){
      c.drawImage(mascot,-size/2,-size/2,size,size);
    }else{
      c.fillStyle=opts.bodyColor||'#3f8fe0';
      roundRect(c,-size/2,-size/2,size,size,8); c.fill();
      c.lineWidth=2.6; c.strokeStyle='#1e2a38'; c.stroke();
    }
    c.restore();

    /* state rings */
    if(opts.alreadyBattled){
      c.save();
      c.setLineDash([4,4]);
      c.strokeStyle='rgba(70,86,106,.75)'; c.lineWidth=2;
      c.beginPath(); c.arc(p.x,p.y-hop,size/2+4,0,Math.PI*2); c.stroke();
      c.restore();
    }
    if(p.state==='battling'){
      c.save();
      var pulse=1+Math.sin((opts.time||0)/180)*0.06;
      c.strokeStyle='#d13d22'; c.lineWidth=3;
      c.beginPath(); c.arc(p.x,p.y,(size/2+5)*pulse,0,Math.PI*2); c.stroke();
      c.strokeStyle='rgba(255,255,255,.6)'; c.lineWidth=1.2; c.stroke();
      c.restore();
    }

    if(opts.isMe){
      var ay=p.y-size/2-hop-13+Math.sin((opts.time||0)/260)*2.2;
      c.save();
      c.fillStyle='#ffc63c'; c.strokeStyle='#1e2a38'; c.lineWidth=2.2; c.lineJoin='round';
      c.beginPath(); c.moveTo(p.x,ay+7); c.lineTo(p.x-6,ay-2); c.lineTo(p.x+6,ay-2); c.closePath();
      c.fill(); c.stroke();
      c.restore();
    }

    var label=p.nickname+(opts.teamLabel||'');
    nameplate(c,p.x,p.y-size/2-(opts.isMe?26:13)-hop,label,!!opts.isMe);
    c.restore();
  }

  /* ===================================================================
     ONE-SHOT EFFECTS
     Short bursts the page asks for - opening a treasure chest, mostly.
     They live on the map for under a second and clean themselves up.
     =================================================================== */

  var effects=[];

  function now(){ return performance.now?performance.now():Date.now(); }

  function addEffect(e){
    e.start=now();
    e.life=e.life||1500;
    effects.push(e);
    if(effects.length>12) effects.splice(0,effects.length-12);
  }

  function outlinedText(c,text,x,y,size,fill){
    c.save();
    c.font='900 '+size+'px '+FONT;
    c.textAlign='center'; c.textBaseline='middle';
    c.lineJoin='round';
    c.strokeStyle='#1e2a38'; c.lineWidth=size*0.34;
    c.strokeText(text,x,y);
    c.fillStyle=fill; c.fillText(text,x,y);
    c.restore();
  }

  function paintTreasureBurst(c,e,k){
    var win=!!e.win;
    var ease=1-Math.pow(1-k,3);
    c.save();
    /* shock ring */
    if(k<0.55){
      var rk=k/0.55;
      c.globalAlpha=(1-rk)*0.9;
      c.strokeStyle=win?'#ffd341':'#aab6c4';
      c.lineWidth=5-rk*3;
      c.beginPath(); c.arc(e.x,e.y,10+rk*36,0,Math.PI*2); c.stroke();
      c.strokeStyle='rgba(255,255,255,.8)';
      c.lineWidth=2-rk*1.4;
      c.stroke();
    }
    /* coins / dust thrown out of the chest */
    var n=win?9:5;
    for(var i=0;i<n;i++){
      var a=(Math.PI*2/n)*i-Math.PI/2+hash2(i,e.x)*0.5;
      var d=(12+ease*34)*(0.7+hash2(i,7)*0.6);
      var px=e.x+Math.cos(a)*d;
      var py=e.y+Math.sin(a)*d*0.72-ease*12;
      c.globalAlpha=Math.max(0,1-k*1.25);
      if(win){
        c.fillStyle='#ffd341';
        c.beginPath(); c.ellipse(px,py,3.6,3.6*(0.5+Math.abs(Math.sin(k*9+i))*0.5),0,0,Math.PI*2); c.fill();
        c.strokeStyle='#8d5526'; c.lineWidth=1.3; c.stroke();
      }else{
        c.fillStyle='rgba(190,200,212,.9)';
        c.beginPath(); c.arc(px,py,2.6,0,Math.PI*2); c.fill();
      }
    }
    /* the score that floats up out of the chest */
    c.globalAlpha=k<0.70?1:Math.max(0,1-(k-0.70)/0.30);
    outlinedText(c,e.text,e.x,e.y-16-ease*30,win?17:14,win?'#ffd341':'#e3e9ef');
    c.restore();
  }

  function paintEffects(c,t){
    for(var i=effects.length-1;i>=0;i--){
      var e=effects[i];
      var k=(t-e.start)/e.life;
      if(k>=1||k<0){ effects.splice(i,1); continue; }
      if(e.type==='treasure') paintTreasureBurst(c,e,k);
    }
  }

  /* A live battle is drawn as a taut link between the two characters with a
     VS badge on it, so a teacher can see who is fighting whom at a glance. */
  function paintBattleLinks(c,battles,byId,t,layer){
    (battles||[]).forEach(function(b){
      var ids=b.player_ids||[];
      var a=byId[ids[0]], d=byId[ids[1]];
      if(!a||!d) return;
      var gap=Math.hypot(a.x-d.x,a.y-d.y);
      c.save();
      if(layer==='ground'){
        /* a taut rope on the grass - only worth drawing when they are apart */
        if(gap>20){
          c.setLineDash([7,6]);
          c.lineDashOffset=-(t/26)%13;
          c.lineCap='round';
          c.strokeStyle='rgba(30,42,56,.55)';
          c.lineWidth=5;
          c.beginPath(); c.moveTo(a.x,a.y); c.lineTo(d.x,d.y); c.stroke();
          c.strokeStyle='#ff6a4d';
          c.lineWidth=2.6;
          c.beginPath(); c.moveTo(a.x,a.y); c.lineTo(d.x,d.y); c.stroke();
          c.setLineDash([]);
        }
        /* a glow under both fighters so the pair reads even when stacked */
        [a,d].forEach(function(p){
          var g=c.createRadialGradient(p.x,p.y+13,2,p.x,p.y+13,26);
          g.addColorStop(0,'rgba(255,106,77,.40)');
          g.addColorStop(1,'rgba(255,106,77,0)');
          c.fillStyle=g;
          c.beginPath(); c.ellipse(p.x,p.y+13,26,11,0,0,Math.PI*2); c.fill();
        });
      }else{
        /* the badge rides above the pair, clear of the characters */
        var pulse=(Math.sin(t/260)+1)/2;
        var mx=(a.x+d.x)/2;
        var my=Math.min(a.y,d.y)-34-pulse*2.2;
        var r=13;
        c.fillStyle='#ff6a4d';
        c.beginPath(); c.arc(mx,my,r,0,Math.PI*2); c.fill();
        c.strokeStyle='#1e2a38'; c.lineWidth=2.8; c.stroke();
        c.fillStyle='#fff6ec';
        c.font='900 12px '+FONT;
        c.textAlign='center'; c.textBaseline='middle';
        c.fillText('VS',mx,my+0.6);
        /* little tail pointing down at the fight */
        c.fillStyle='#ff6a4d';
        c.beginPath();
        c.moveTo(mx-5,my+r-2); c.lineTo(mx+5,my+r-2); c.lineTo(mx,my+r+7);
        c.closePath(); c.fill();
        c.strokeStyle='#1e2a38'; c.lineWidth=2.4; c.stroke();
      }
      c.restore();
    });
  }

  /* ===================================================================
     SCENE
     =================================================================== */

  function paintScene(c,o){
    var w=o.width, h=o.height;
    c.setTransform(1,0,0,1,0,0);
    c.clearRect(0,0,w,h);

    var walls=o.walls||[];
    if(o.bgImage&&o.bgImage.complete&&o.bgImage.naturalWidth>0){
      c.drawImage(o.bgImage,0,0,w,h);
      /* a teacher supplied background still gets the island rim + blocks so
         walkable and blocked areas stay obvious */
      c.save();
      c.strokeStyle='rgba(30,42,56,.85)'; c.lineWidth=4; c.lineJoin='round';
      roundRect(c,2,2,w-4,h-4,24); c.stroke();
      c.restore();
      var ws=walls.slice().sort(function(a,b){return (a.y+a.h)-(b.y+b.h);});
      for(var i=0;i<ws.length;i++) paintWall(c,ws[i]);
    }else{
      c.drawImage(ensureGround(w,h,walls,'world'),0,0);
      paintShoreFoam(c,w,h,o.time||0);
    }

    var t=o.time||0;
    var solved=o.solvedIds||{has:function(){return false;}};
    (o.chests||[]).forEach(function(ch){ paintChest(c,ch,solved.has(ch.id),t); });

    /* the battle rope sits on the ground, under the characters */
    var byId=null;
    if((o.battles||[]).length){
      byId={};
      (o.players||[]).forEach(function(p){ byId[p.id]=p; });
      paintBattleLinks(c,o.battles,byId,t,'ground');
    }

    /* painter's algorithm: anything whose base sits lower on the screen is
       drawn later, so characters really do walk behind the scenery */
    var players=(o.players||[]).slice().sort(function(a,b){return a.y-b.y;});
    players.forEach(function(p){
      var opts=o.playerOptions?o.playerOptions(p):{};
      opts.time=t;
      paintPlayer(c,p,opts);
      /* redraw the blocks this character is standing behind */
      for(var i=0;i<walls.length;i++){
        var wl=walls[i];
        if((wl.y+wl.h)<=(p.y+15)) continue;
        if(p.x+22<wl.x||p.x-22>wl.x+wl.w) continue;
        if(p.y-26>wl.y+wl.h||p.y+22<wl.y) continue;
        paintWall(c,wl);
      }
    });

    if(byId) paintBattleLinks(c,o.battles,byId,t,'badge');
    paintEffects(c,t);
  }

  function forget(ids){
    Object.keys(gait).forEach(function(id){ if(!ids||!ids.has(id)) delete gait[id]; });
  }

  return {paintScene:paintScene,paintWall:paintWall,paintChest:paintChest,
          paintPlayer:paintPlayer,roundRect:roundRect,forget:forget,
          burst:addEffect,
          resetGround:function(){groundCache=null;groundKey='';}};
})();
"""
