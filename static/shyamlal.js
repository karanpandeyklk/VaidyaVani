/*!
 * Shyamlal - Vaidya Vani health chatbot widget (v3 UI)
 * Drop-in: add  <script src="/static/shyamlal.js" defer></script>  before </body>
 *
 * Optional config (define BEFORE the script tag):
 *   window.SHYAMLAL_CONFIG = {
 *     endpoint: "/api/ask",
 *     mode: "auto",            // "auto" = inside the Ask tab if found, "float" = floating bubble
 *     mount: "#t3",
 *     questionField: "question",
 *     languageField: null,
 *     token: null
 *   };
 */
(function () {
  "use strict";
  if (window.__shyamlalLoaded) return;
  window.__shyamlalLoaded = true;

  const cfg = Object.assign(
    {
      endpoint: "/api/ask",
      openSelector: "[data-shyamlal-open]",
      questionField: "question",
      mode: "auto",
      mount: "#t3",
      askTab: "t3",
      languageField: null,
      token: null,
      topOffset: 0,      // force the height of your fixed top bar (px) if auto-detection ever fails
      bottomOffset: 0,   // same for a fixed bottom bar
    },
    window.SHYAMLAL_CONFIG || {}
  );

  const NAME = "Shyamlal";
  const LANGS = {
    hi: { label: "हिन्दी", speech: "hi-IN" },
    en: { label: "English", speech: "en-IN" },
    bn: { label: "বাংলা", speech: "bn-IN" },
    ta: { label: "தமிழ்", speech: "ta-IN" },
    te: { label: "తెలుగు", speech: "te-IN" },
    mr: { label: "मराठी", speech: "mr-IN" },
  };
  const GREETING = {
    hi: "नमस्ते! मैं श्यामलाल हूँ, आपका स्वास्थ्य सहायक। दवाइयों, लक्षणों या अपनी पर्ची के बारे में कुछ भी पूछिए।",
    en: "Namaste! I'm Shyamlal, your health assistant. Ask me about medicines, symptoms or your prescription.",
    bn: "নমস্কার! আমি শ্যামলাল, আপনার স্বাস্থ্য সহায়ক। ওষুধ, উপসর্গ বা প্রেসক্রিপশন নিয়ে জিজ্ঞাসা করুন।",
    ta: "வணக்கம்! நான் சியாம்லால், உங்கள் சுகாதார உதவியாளர். மருந்துகள், அறிகுறிகள் பற்றி கேளுங்கள்.",
    te: "నమస్తే! నేను శ్యామ్‌లాల్, మీ ఆరోగ్య సహాయకుడిని. మందులు, లక్షణాల గురించి అడగండి.",
    mr: "नमस्कार! मी श्यामलाल, तुमचा आरोग्य सहाय्यक. औषधे, लक्षणे किंवा प्रिस्क्रिप्शनबद्दल विचारा.",
  };
  const PLACEHOLDER = {
    hi: "अपना सवाल लिखें…",
    en: "Type your question…",
    bn: "আপনার প্রশ্ন লিখুন…",
    ta: "உங்கள் கேள்வியை எழுதுங்கள்…",
    te: "మీ ప్రశ్న రాయండి…",
    mr: "तुमचा प्रश्न लिहा…",
  };
  const LISTENING = {
    hi: "सुन रहा हूँ…", en: "Listening…", bn: "শুনছি…", ta: "கேட்கிறேன்…", te: "వింటున్నాను…", mr: "ऐकत आहे…",
  };
  const CHIPS = {
    hi: ["बुखार में क्या करें?", "दवा कब लेनी है?", "सिरदर्द के उपाय", "गर्भावस्था में सावधानी"],
    en: ["What to do for fever?", "When should I take my medicine?", "Headache remedies", "Pregnancy care tips"],
    bn: ["জ্বরে কী করব?", "ওষুধ কখন খাব?", "মাথাব্যথার উপায়"],
    ta: ["காய்ச்சலுக்கு என்ன செய்வது?", "மருந்து எப்போது எடுக்க வேண்டும்?"],
    te: ["జ్వరం వస్తే ఏమి చేయాలి?", "మందు ఎప్పుడు వేసుకోవాలి?"],
    mr: ["तापावर काय करावे?", "औषध केव्हा घ्यावे?"],
  };
  const CARD_ICONS = ["thermo", "pill", "zap", "heart"];
  const EMERGENCY = [
    "chest pain", "can't breathe", "cannot breathe", "breathing problem", "heavy bleeding",
    "unconscious", "stroke", "seizure", "snake bite", "poison", "suicide",
    "सीने में दर्द", "सांस", "बेहोश", "खून", "साँप", "ज़हर",
  ];

  /* ---------- icons (inline SVG) ---------- */
  const ICON = {
    mic: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v4"/>',
    send: '<path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z"/>',
    trash: '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6"/>',
    close: '<path d="M18 6 6 18M6 6l12 12"/>',
    speaker: '<path d="M11 5 6 9H2v6h4l5 4V5zM15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"/>',
    chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    phone: '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/>',
    thermo: '<path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/>',
    pill: '<path d="m10.5 20.5 10-10a4.95 4.95 0 1 0-7-7l-10 10a4.95 4.95 0 1 0 7 7z"/><path d="m8.5 8.5 7 7"/>',
    zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    heart: '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7z"/>',
    down: '<path d="m6 9 6 6 6-6"/>',
    copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  };
  function ico(name, size) {
    size = size || 20;
    return '<svg viewBox="0 0 24 24" width="' + size + '" height="' + size + '" fill="none" stroke="currentColor" ' +
      'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICON[name] + "</svg>";
  }

  const store = {
    get(k, d) { try { const v = sessionStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch (e) {} },
  };

  let lang = store.get("shy_lang", null) || (function () {
    const u = findSession(), c = u && u.lang_code ? String(u.lang_code).split("-")[0] : "hi";
    return LANGS[c] ? c : "hi";
  })();
  let history = store.get("shy_hist", []);
  let schema = { q: cfg.questionField, lang: cfg.languageField };
  let busy = false;
  let recog = null;
  let listening = false;

  /* ---------- styles ---------- */
  const css = `
  .shy-root{
    --shy-g:#0f766e;--shy-g2:#14b8a6;--shy-bg:#ffffff;--shy-fg:#0f172a;--shy-mut:#64748b;
    --shy-bot:#f1f5f9;--shy-bot-bd:#e2e8f0;--shy-bd:#e2e8f0;--shy-in:#f8fafc;
    --shy-chip:#0f766e;--shy-chip-bg:#f0fdfa;--shy-chip-bd:#99f6e4;--shy-ring:rgba(20,184,166,.28);
    --shy-wrap:820px;
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans","Noto Sans Devanagari","Noto Sans Bengali","Noto Sans Tamil","Noto Sans Telugu",sans-serif;
    position:fixed;right:20px;bottom:20px;z-index:99999;-webkit-font-smoothing:antialiased}
  @media(prefers-color-scheme:dark){.shy-root{
    --shy-bg:#0b1220;--shy-fg:#e6edf6;--shy-mut:#94a3b8;--shy-bot:#152033;--shy-bot-bd:#22314a;--shy-bd:#1f2c42;--shy-in:#101a2c;
    --shy-chip:#5eead4;--shy-chip-bg:rgba(20,184,166,.10);--shy-chip-bd:rgba(94,234,212,.35);--shy-ring:rgba(94,234,212,.25)}}
  .shy-root *{box-sizing:border-box}
  .shy-root svg{display:block;flex:none}
  .shy-root button{font-family:inherit}

  /* floating launcher */
  .shy-fab{position:relative;width:62px;height:62px;border-radius:50%;border:0;cursor:pointer;color:#fff;display:flex;align-items:center;justify-content:center;
    background:linear-gradient(135deg,var(--shy-g),var(--shy-g2));box-shadow:0 10px 28px rgba(15,118,110,.45);transition:transform .2s}
  .shy-fab:hover{transform:scale(1.07)}
  .shy-fab:before{content:"";position:absolute;inset:0;border-radius:50%;border:2px solid var(--shy-g2);animation:shyRing 2.6s infinite}

  /* window */
  .shy-win{position:absolute;right:0;bottom:78px;width:400px;max-width:calc(100vw - 24px);height:600px;max-height:calc(100vh - 110px);
    background:var(--shy-bg);color:var(--shy-fg);border:1px solid var(--shy-bd);border-radius:22px;display:none;flex-direction:column;
    overflow:hidden;box-shadow:0 28px 70px rgba(2,8,23,.32)}
  .shy-win.open{display:flex;animation:shyUp .28s cubic-bezier(.2,.8,.2,1)}
  @keyframes shyUp{from{opacity:0;transform:translateY(14px) scale(.98)}to{opacity:1;transform:none}}
  @keyframes shyIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
  @keyframes shyRing{0%{transform:scale(1);opacity:.55}100%{transform:scale(1.7);opacity:0}}

  /* header */
  .shy-head{position:relative;overflow:hidden;display:flex;align-items:center;gap:12px;padding:15px 18px;color:#fff;
    background:linear-gradient(120deg,#0a4f4a 0%,var(--shy-g) 45%,var(--shy-g2) 100%)}
  .shy-head:before,.shy-head:after{content:"";position:absolute;border-radius:50%;background:rgba(255,255,255,.09);pointer-events:none}
  .shy-head:before{right:-34px;top:-56px;width:160px;height:160px}
  .shy-head:after{left:38%;bottom:-78px;width:130px;height:130px;background:rgba(255,255,255,.06)}
  .shy-head>*{position:relative;z-index:1}
  .shy-av{position:relative;width:44px;height:44px;border-radius:50%;background:#fff;color:var(--shy-g);display:flex;align-items:center;justify-content:center;
    font-weight:700;font-size:22px;flex:none;box-shadow:0 0 0 3px rgba(255,255,255,.3)}
  .shy-av:after{content:"";position:absolute;right:0;bottom:0;width:12px;height:12px;border-radius:50%;background:#4ade80;border:2px solid var(--shy-g)}
  .shy-ti{flex:1;min-width:0;line-height:1.25}
  .shy-ti b{display:block;font-size:17px;font-weight:650;letter-spacing:.01em}
  .shy-ti span{display:block;font-size:12.5px;opacity:.9;margin-top:2px}
  .shy-head select{appearance:none;-webkit-appearance:none;border:1px solid rgba(255,255,255,.38);border-radius:999px;
    padding:7px 30px 7px 14px;font:inherit;font-size:13px;font-weight:500;background-color:rgba(255,255,255,.16);color:#fff;cursor:pointer;
    background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='3' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
    background-repeat:no-repeat;background-position:right 11px center;max-width:130px;backdrop-filter:blur(6px)}
  .shy-head select:hover{background-color:rgba(255,255,255,.26)}
  .shy-head select option{color:#0f172a;background:#fff}
  .shy-ib{background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.3);color:#fff;width:36px;height:36px;border-radius:50%;
    cursor:pointer;display:flex;align-items:center;justify-content:center;transition:background .15s,transform .15s}
  .shy-ib:hover{background:rgba(255,255,255,.3);transform:scale(1.06)}

  /* emergency banner */
  .shy-sos{display:none;align-items:center;gap:10px;background:linear-gradient(90deg,#b91c1c,#dc2626);color:#fff;padding:10px 18px;font-size:13.5px;font-weight:600}
  .shy-sos a{color:#fff;font-weight:700;text-decoration:underline}

  /* message area */
  .shy-body{position:relative;flex:1;min-height:0;display:flex}
  .shy-msgs{flex:1;min-width:0;overflow-y:auto;padding:20px max(16px,calc((100% - var(--shy-wrap))/2));display:flex;flex-direction:column;gap:14px;scroll-behavior:smooth;
    background:
      radial-gradient(circle at 12% 0%,rgba(20,184,166,.09),transparent 38%),
      radial-gradient(circle at 100% 100%,rgba(15,118,110,.07),transparent 40%),
      var(--shy-bg)}
  .shy-msgs::-webkit-scrollbar{width:8px}.shy-msgs::-webkit-scrollbar-thumb{background:var(--shy-bd);border-radius:8px}

  .shy-day{align-self:center;font-size:11.5px;color:var(--shy-mut);background:var(--shy-bot);border:1px solid var(--shy-bot-bd);padding:3px 12px;border-radius:999px}

  /* welcome hero */
  .shy-hero{margin:auto;width:100%;max-width:560px;text-align:center;padding:6px 0;animation:shyIn .5s ease both}
  .shy-hav{position:relative;width:80px;height:80px;margin:0 auto 14px;border-radius:50%;display:flex;align-items:center;justify-content:center;
    background:linear-gradient(135deg,var(--shy-g),var(--shy-g2));color:#fff;font-size:38px;font-weight:700;box-shadow:0 12px 32px rgba(15,118,110,.38)}
  .shy-hav:before,.shy-hav:after{content:"";position:absolute;inset:0;border-radius:50%;border:2px solid var(--shy-g2);opacity:0;animation:shyRing 2.8s infinite}
  .shy-hav:after{animation-delay:1.4s}
  .shy-hero h2{margin:0;font-size:23px;font-weight:700;letter-spacing:.01em;
    background:linear-gradient(120deg,var(--shy-g),var(--shy-g2));-webkit-background-clip:text;background-clip:text;color:transparent}
  .shy-hero p{margin:8px auto 0;max-width:440px;font-size:14.5px;line-height:1.55;color:var(--shy-mut)}
  .shy-cards{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:20px;text-align:left}
  .shy-card{display:flex;align-items:center;gap:11px;padding:12px 14px;border-radius:14px;border:1px solid var(--shy-bot-bd);background:var(--shy-bot);
    color:var(--shy-fg);font-size:13.5px;font-weight:500;line-height:1.35;cursor:pointer;text-align:left;transition:transform .15s,border-color .15s,box-shadow .15s}
  .shy-card:hover{transform:translateY(-2px);border-color:var(--shy-g2);box-shadow:0 8px 20px rgba(15,118,110,.14)}
  .shy-ci{width:36px;height:36px;border-radius:11px;display:flex;align-items:center;justify-content:center;flex:none;
    background:var(--shy-chip-bg);color:var(--shy-chip);border:1px solid var(--shy-chip-bd)}
  .shy-hnote{display:inline-flex;align-items:center;gap:6px;margin-top:18px;font-size:12px;color:var(--shy-mut)}

  /* message rows */
  .shy-row{display:flex;gap:9px;align-items:flex-end;animation:shyIn .3s ease both}
  .shy-row.user{justify-content:flex-end}
  .shy-mav{width:30px;height:30px;border-radius:50%;background:linear-gradient(135deg,var(--shy-g),var(--shy-g2));color:#fff;font-weight:700;font-size:14px;
    display:flex;align-items:center;justify-content:center;flex:none;margin-bottom:20px}
  .shy-row.typing .shy-mav{margin-bottom:0}
  .shy-col{display:flex;flex-direction:column;max-width:80%;min-width:0}
  .shy-row.user .shy-col{align-items:flex-end}
  .shy-m{padding:11px 15px;border-radius:18px;font-size:15px;line-height:1.55;word-wrap:break-word;overflow-wrap:anywhere}
  .shy-m.bot{background:var(--shy-bot);border:1px solid var(--shy-bot-bd);border-bottom-left-radius:5px}
  .shy-m.user{background:linear-gradient(135deg,var(--shy-g),var(--shy-g2));color:#fff;border-bottom-right-radius:5px;box-shadow:0 6px 16px rgba(15,118,110,.28)}
  .shy-m.err{background:#fef2f2;border-color:#fecaca;color:#991b1b}
  @media(prefers-color-scheme:dark){.shy-m.err{background:#2a1215;border-color:#7f1d1d;color:#fecaca}}
  .shy-m p{margin:0}.shy-m p+p{margin-top:6px}
  .shy-m ul,.shy-m ol{margin:6px 0 2px;padding-left:20px}.shy-m li{margin:2px 0}
  .shy-gap{height:6px}
  .shy-meta{display:flex;align-items:center;gap:4px;margin-top:5px;padding:0 4px;font-size:11.5px;color:var(--shy-mut)}
  .shy-act{display:inline-flex;align-items:center;gap:5px;border:0;background:transparent;color:var(--shy-mut);font-size:12px;cursor:pointer;
    padding:3px 8px;border-radius:999px;transition:all .15s}
  .shy-act:hover{color:var(--shy-chip);background:var(--shy-chip-bg)}
  .shy-typ{display:flex;gap:5px;padding:15px 16px}
  .shy-typ i{width:7px;height:7px;border-radius:50%;background:var(--shy-mut);animation:shyB 1.2s infinite}
  .shy-typ i:nth-child(2){animation-delay:.15s}.shy-typ i:nth-child(3){animation-delay:.3s}
  @keyframes shyB{0%,60%,100%{transform:none;opacity:.4}30%{transform:translateY(-5px);opacity:1}}

  /* scroll-to-bottom */
  .shy-downbtn{position:absolute;right:16px;bottom:12px;width:38px;height:38px;border-radius:50%;border:1px solid var(--shy-bd);background:var(--shy-bg);
    color:var(--shy-fg);display:flex;align-items:center;justify-content:center;cursor:pointer;box-shadow:0 6px 18px rgba(2,8,23,.18);
    opacity:0;transform:translateY(8px);pointer-events:none;transition:all .2s}
  .shy-downbtn.show{opacity:1;transform:none;pointer-events:auto}

  /* voice listening bar */
  .shy-listen{display:none;align-items:center;justify-content:center;gap:12px;padding:10px;color:#b91c1c;font-weight:600;font-size:14px;
    background:rgba(220,38,38,.07);border-top:1px solid rgba(220,38,38,.22)}
  .shy-listen.on{display:flex}
  .shy-wave{display:flex;gap:3px;align-items:center;height:20px}
  .shy-wave i{width:3px;height:100%;border-radius:2px;background:#dc2626;animation:shyW 1s ease-in-out infinite}
  .shy-wave i:nth-child(2){animation-delay:.1s}.shy-wave i:nth-child(3){animation-delay:.2s}
  .shy-wave i:nth-child(4){animation-delay:.3s}.shy-wave i:nth-child(5){animation-delay:.4s}
  @keyframes shyW{0%,100%{transform:scaleY(.25)}50%{transform:scaleY(1)}}
  @media(prefers-color-scheme:dark){.shy-listen{color:#fca5a5}.shy-wave i{background:#f87171}}

  /* input bar */
  .shy-foot{border-top:1px solid var(--shy-bd);padding:12px max(12px,calc((100% - var(--shy-wrap))/2)) 6px;display:flex;gap:8px;align-items:center;background:var(--shy-bg)}
  .shy-in{flex:1;min-width:0;border:1px solid var(--shy-bd);background:var(--shy-in);color:var(--shy-fg);border-radius:24px;padding:11px 18px;
    font:inherit;font-size:15px;line-height:1.4;resize:none;max-height:100px;outline:none;transition:border-color .15s,box-shadow .15s}
  .shy-in::placeholder{color:var(--shy-mut)}
  .shy-in:focus{border-color:var(--shy-g2);box-shadow:0 0 0 4px var(--shy-ring)}
  .shy-btn{width:44px;height:44px;border-radius:50%;border:0;cursor:pointer;flex:none;color:#fff;
    display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,var(--shy-g),var(--shy-g2));
    box-shadow:0 6px 16px rgba(15,118,110,.32);transition:transform .15s,opacity .15s,box-shadow .15s}
  .shy-btn:hover:not(:disabled){transform:scale(1.07)}
  .shy-btn.mic{background:var(--shy-bot);color:var(--shy-fg);border:1px solid var(--shy-bd);box-shadow:none}
  .shy-btn.mic.on{background:#dc2626;border-color:#dc2626;color:#fff;animation:shyP 1s infinite}
  @keyframes shyP{50%{box-shadow:0 0 0 9px rgba(220,38,38,.22)}}
  .shy-btn:disabled{opacity:.45;cursor:not-allowed;box-shadow:none}
  .shy-btn:focus-visible,.shy-ib:focus-visible,.shy-card:focus-visible,.shy-act:focus-visible,.shy-head select:focus-visible,.shy-downbtn:focus-visible{outline:2px solid #fff;outline-offset:2px}
  .shy-foot .shy-btn:focus-visible,.shy-msgs .shy-card:focus-visible,.shy-msgs .shy-act:focus-visible,.shy-downbtn:focus-visible{outline-color:var(--shy-g2)}
  .shy-disc{display:flex;align-items:center;justify-content:center;gap:6px;text-align:center;font-size:11.5px;color:var(--shy-mut);padding:2px 12px 10px;background:var(--shy-bg)}

  @media(prefers-reduced-motion:reduce){.shy-root *{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
  @media(max-width:480px){.shy-root{right:12px;bottom:12px}
    .shy-win{position:fixed;inset:0;width:100%;max-width:none;height:100%;max-height:none;border-radius:0;border:0}
    .shy-col{max-width:86%}}
  @media(max-width:380px){.shy-cards{grid-template-columns:1fr}}

  /* inline mode (inside the Ask tab) */
  .shy-root.shy-inline{position:static;right:auto;bottom:auto;margin:0;padding:0;width:100%}
  .shy-root.shy-inline .shy-fab,.shy-root.shy-inline .shy-close{display:none}
  .shy-root.shy-inline .shy-win{position:relative;display:flex;width:100%;max-width:1000px;margin:0 auto;height:var(--shy-h,calc(100dvh - 200px));min-height:320px;max-height:none;
    box-shadow:0 4px 22px rgba(2,8,23,.10);border-radius:20px;animation:none}
  @media(max-width:480px){.shy-root.shy-inline .shy-win{position:relative;height:var(--shy-h,calc(100dvh - 200px));border:1px solid var(--shy-bd);border-radius:16px}}
  `;
  const style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);

  /* ---------- DOM ---------- */
  const root = document.createElement("div");
  root.className = "shy-root";
  root.innerHTML = `
    <div class="shy-win" role="dialog" aria-label="${NAME} chatbot">
      <div class="shy-head">
        <div class="shy-av">श</div>
        <div class="shy-ti"><b>${NAME}</b><span>Online · Health assistant</span></div>
        <select class="shy-lang" aria-label="Language"></select>
        <button class="shy-ib shy-clear" title="Clear chat" aria-label="Clear chat">${ico("trash", 17)}</button>
        <button class="shy-ib shy-close" title="Close" aria-label="Close">${ico("close", 17)}</button>
      </div>
      <div class="shy-sos" role="alert">${ico("phone", 18)}<span>Emergency? Call <a href="tel:108">108</a> (ambulance) now.</span></div>
      <div class="shy-body">
        <div class="shy-msgs" aria-live="polite"></div>
        <button class="shy-downbtn" aria-label="Scroll to latest" title="Latest">${ico("down", 18)}</button>
      </div>
      <div class="shy-listen" role="status"><div class="shy-wave"><i></i><i></i><i></i><i></i><i></i></div><span class="shy-ltxt"></span></div>
      <div class="shy-foot">
        <button class="shy-btn mic" title="Speak" aria-label="Speak">${ico("mic", 20)}</button>
        <textarea class="shy-in" rows="1" placeholder="${PLACEHOLDER[lang] || PLACEHOLDER.en}" aria-label="Your question"></textarea>
        <button class="shy-btn shy-send" title="Send" aria-label="Send" disabled>${ico("send", 19)}</button>
      </div>
      <div class="shy-disc">${ico("shield", 13)}<span>General health information, not a doctor's advice.</span></div>
    </div>
    <button class="shy-fab" aria-label="Chat with ${NAME}" title="Chat with ${NAME}">${ico("chat", 26)}</button>`;
  const mountEl = cfg.mode !== "float" ? document.querySelector(cfg.mount) : null;
  const inline = !!mountEl;
  if (inline) {
    root.classList.add("shy-inline");
    Array.prototype.forEach.call(mountEl.children, (c) => { c.style.display = "none"; }); // hide the old Ask box
    mountEl.appendChild(root);
  } else {
    document.body.appendChild(root);
  }

  const $ = (s) => root.querySelector(s);
  const win = $(".shy-win"), msgs = $(".shy-msgs"), input = $(".shy-in"), sendBtn = $(".shy-send"),
    micBtn = $(".mic"), sos = $(".shy-sos"), langSel = $(".shy-lang"), downBtn = $(".shy-downbtn"),
    listenBar = $(".shy-listen"), listenTxt = $(".shy-ltxt");
  listenTxt.textContent = LISTENING[lang] || LISTENING.en;

  Object.keys(LANGS).forEach((k) => {
    const o = document.createElement("option");
    o.value = k; o.textContent = LANGS[k].label; langSel.appendChild(o);
  });
  langSel.value = lang;

  /* ---------- helpers ---------- */
  function esc(s) { return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function fmt(s) {
    // tiny, safe markdown: **bold**, bullet and numbered lists, paragraphs
    const inl = (t) => t.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    const lines = esc(s).split(/\n/);
    let out = "", list = null;
    lines.forEach((ln) => {
      const m = ln.match(/^\s*(?:[-•*]|\d+[.)])\s+(.*)$/);
      if (m) {
        const tag = /^\s*\d/.test(ln) ? "ol" : "ul";
        if (list !== tag) { if (list) out += "</" + list + ">"; out += "<" + tag + ">"; list = tag; }
        out += "<li>" + inl(m[1]) + "</li>";
      } else {
        if (list) { out += "</" + list + ">"; list = null; }
        out += ln.trim() === "" ? '<div class="shy-gap"></div>' : "<p>" + inl(ln) + "</p>";
      }
    });
    if (list) out += "</" + list + ">";
    return out;
  }
  function clock(ts) { try { return new Date(ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); } catch (e) { return ""; } }
  function scroll() { msgs.scrollTop = msgs.scrollHeight; }
  function syncSend() { sendBtn.disabled = busy || !input.value.trim(); }

  function hideHero() { const h = msgs.querySelector(".shy-hero"); if (h) h.remove(); }
  function showHero() {
    hideHero();
    const h = document.createElement("div");
    h.className = "shy-hero";
    h.innerHTML = '<div class="shy-hav">श</div><h2>' + NAME + "</h2><p>" + esc(GREETING[lang]) + '</p><div class="shy-cards"></div>' +
      '<div class="shy-hnote">' + ico("shield", 13) + "<span>Private · Free · Works with voice</span></div>";
    const wrap = h.querySelector(".shy-cards");
    (CHIPS[lang] || CHIPS.en).forEach((c, i) => {
      const b = document.createElement("button");
      b.className = "shy-card";
      b.innerHTML = '<span class="shy-ci">' + ico(CARD_ICONS[i % CARD_ICONS.length], 18) + "</span><span></span>";
      b.lastChild.textContent = c;
      b.onclick = () => send(c);
      wrap.appendChild(b);
    });
    msgs.prepend(h);
  }
  function ensureDay() {
    if (msgs.querySelector(".shy-day")) return;
    const d = document.createElement("div");
    d.className = "shy-day";
    try { d.textContent = new Date().toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" }); } catch (e) { d.textContent = "Today"; }
    msgs.appendChild(d);
  }
  function addNote(text) {
    const d = document.createElement("div");
    d.className = "shy-day"; d.textContent = text;
    msgs.appendChild(d); scroll();
  }

  function addMsg(text, who, opts) {
    opts = opts || {};
    hideHero(); ensureDay();
    const ts = opts.ts || Date.now();
    const row = document.createElement("div");
    row.className = "shy-row " + who;
    row.innerHTML = (who === "bot" ? '<div class="shy-mav">श</div>' : "") +
      '<div class="shy-col"><div class="shy-m ' + who + (opts.err ? " err" : "") + '">' + fmt(text) + "</div>" +
      '<div class="shy-meta"><span>' + clock(ts) + "</span></div></div>";
    if (who === "bot" && !opts.err) {
      const meta = row.querySelector(".shy-meta");
      if ("speechSynthesis" in window) {
        const sp = document.createElement("button");
        sp.className = "shy-act"; sp.innerHTML = ico("speaker", 14) + "<span>Listen</span>";
        sp.onclick = () => speak(text);
        meta.appendChild(sp);
      }
      const cp = document.createElement("button");
      cp.className = "shy-act"; cp.innerHTML = ico("copy", 14) + "<span>Copy</span>";
      cp.onclick = () => copyText(cp, text);
      meta.appendChild(cp);
    }
    msgs.appendChild(row); scroll();
    if (!opts.noSave) { history.push({ t: text, w: who, e: !!opts.err, ts: ts }); store.set("shy_hist", history.slice(-40)); }
    return row;
  }
  function showTyping() {
    const d = document.createElement("div");
    d.className = "shy-row bot typing";
    d.innerHTML = '<div class="shy-mav">श</div><div class="shy-m bot shy-typ"><i></i><i></i><i></i></div>';
    msgs.appendChild(d); scroll(); return d;
  }
  function speak(text) {
    try {
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text.replace(/\*\*/g, ""));
      u.lang = LANGS[lang].speech; u.rate = 0.95;
      speechSynthesis.speak(u);
    } catch (e) {}
  }
  function copyText(btn, text) {
    try {
      navigator.clipboard.writeText(text.replace(/\*\*/g, "")).then(() => {
        const old = btn.innerHTML;
        btn.innerHTML = ico("check", 14) + "<span>Copied</span>";
        setTimeout(() => { btn.innerHTML = old; }, 1500);
      });
    } catch (e) {}
  }

  /* ---------- API ---------- */
  function findSession() {
    // Looks through browser storage for the logged-in user object ({token, lang_code, ...})
    for (const st of [localStorage, sessionStorage]) {
      try {
        for (let i = 0; i < st.length; i++) {
          const raw = st.getItem(st.key(i));
          if (!raw) continue;
          try {
            const j = JSON.parse(raw);
            if (j && typeof j === "object" && (j.token || j.access_token)) return j;
            if (typeof j === "string" && /token|jwt|auth/i.test(st.key(i)) && j.length > 10) return { token: j };
          } catch (e) {
            if (/token|jwt|auth/i.test(st.key(i)) && raw.length > 10) return { token: raw };
          }
        }
      } catch (e) {}
    }
    return null;
  }
  function getToken() {
    if (cfg.token) return cfg.token;
    const s = findSession();
    return s ? s.token || s.access_token : null;
  }
  async function discover() {
    if (schema.q) return;
    try {
      const j = await (await fetch("/openapi.json")).json();
      const path = j.paths && j.paths[cfg.endpoint] && j.paths[cfg.endpoint].post;
      let ref = path && path.requestBody && path.requestBody.content["application/json"].schema.$ref;
      const sc = ref && j.components.schemas[ref.split("/").pop()];
      if (sc) {
        const props = sc.properties || {}, names = Object.keys(props), req = sc.required || [];
        schema.q = req.find((k) => props[k].type === "string") ||
          names.find((k) => /^(q|question|query|text|message|prompt)$/i.test(k)) || names[0];
        schema.lang = schema.lang || names.find((k) => /lang/i.test(k));
      }
    } catch (e) {}
    schema.q = schema.q || "question";
  }
  function extract(d) {
    if (typeof d === "string") return d;
    if (d && typeof d === "object") {
      for (const k of ["answer", "reply", "response", "text", "message", "result", "content"]) {
        if (typeof d[k] === "string") return d[k];
        if (d[k] && typeof d[k] === "object") { const r = extract(d[k]); if (r) return r; }
      }
      for (const k in d) if (typeof d[k] === "string" && d[k].length > 2) return d[k];
    }
    return "";
  }
  async function ask(text) {
    await discover();
    const body = {}; body[schema.q] = text;
    if (schema.lang) body[schema.lang] = lang;
    const headers = { "Content-Type": "application/json" };
    let usedHdr = false;
    try { if (typeof hdr === "function") { Object.assign(headers, hdr()); usedHdr = !!headers["Authorization"]; } } catch (e) {}
    const tok = getToken();
    if (tok && !usedHdr) headers["Authorization"] = "Bearer " + tok;
    const r = await fetch(cfg.endpoint, { method: "POST", headers, body: JSON.stringify(body) });
    if (r.status === 401 || r.status === 403) throw new Error("auth");
    if (!r.ok) {
      let d = ""; try { d = (await r.json()).detail || ""; } catch (e) {}
      console.error("[Shyamlal] request failed:", r.status, d);
      throw new Error(typeof d === "string" && d ? d : "http " + r.status);
    }
    const ct = r.headers.get("content-type") || "";
    const data = ct.includes("json") ? await r.json() : await r.text();
    return extract(data) || "Sorry, I could not find an answer.";
  }

  async function send(text) {
    text = (text || input.value).trim();
    if (!text || busy) return;
    busy = true; input.value = ""; input.style.height = "auto"; syncSend();
    addMsg(text, "user");
    const low = text.toLowerCase();
    if (EMERGENCY.some((w) => low.includes(w))) sos.style.display = "flex";
    const typ = showTyping();
    try {
      const a = await ask(text);
      typ.remove(); addMsg(a, "bot");
    } catch (e) {
      typ.remove();
      console.error("[Shyamlal]", e);
      addMsg(e.message === "auth" ? "Please log in first, then ask me again."
        : "Sorry, something went wrong. " + (e.message && !/^Failed to fetch$/i.test(e.message) ? e.message : "Check your connection and try again."),
        "bot", { err: true, noSave: true });
    }
    busy = false; syncSend(); input.focus();
  }

  /* ---------- voice input ---------- */
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) micBtn.style.display = "none";
  function listenState(on) {
    listening = on;
    micBtn.classList.toggle("on", on);
    listenBar.classList.toggle("on", on);
  }
  micBtn.onclick = () => {
    if (!SR) return;
    if (listening && recog) { recog.stop(); return; }
    recog = new SR(); recog.lang = LANGS[lang].speech; recog.interimResults = false;
    recog.onstart = () => listenState(true);
    recog.onend = () => listenState(false);
    recog.onerror = () => listenState(false);
    recog.onresult = (ev) => { input.value = ev.results[0][0].transcript; syncSend(); send(); };
    recog.start();
  };

  /* ---------- events ---------- */
  function openChat() {
    win.classList.add("open");
    fit();
    if (!history.length && !msgs.querySelector(".shy-hero")) showHero();
    setTimeout(() => input.focus(), 50); scroll();
  }
  function closeChat() { win.classList.remove("open"); try { speechSynthesis.cancel(); } catch (e) {} }
  $(".shy-fab").onclick = () => (win.classList.contains("open") ? closeChat() : openChat());
  $(".shy-close").onclick = closeChat;
  $(".shy-clear").onclick = () => {
    history = []; store.set("shy_hist", []); msgs.innerHTML = ""; sos.style.display = "none";
    try { speechSynthesis.cancel(); } catch (e) {}
    showHero();
  };
  langSel.onchange = () => {
    lang = langSel.value; store.set("shy_lang", lang);
    input.placeholder = PLACEHOLDER[lang] || PLACEHOLDER.en;
    listenTxt.textContent = LISTENING[lang] || LISTENING.en;
    if (!history.length) showHero(); else addNote(LANGS[lang].label);
  };
  sendBtn.onclick = () => send();
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
  input.addEventListener("input", () => { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 100) + "px"; syncSend(); });
  msgs.addEventListener("scroll", () => {
    downBtn.classList.toggle("show", msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight > 140);
  });
  downBtn.onclick = () => msgs.scrollTo({ top: msgs.scrollHeight, behavior: "smooth" });

  /* ---------- fit the inline chat between the fixed header and the bottom nav ---------- */
  function barAt(y) {
    // what fixed/sticky bar is really painted at this screen row?
    const W = window.innerWidth, H = window.innerHeight;
    const els = document.elementsFromPoint(W / 2, y);
    for (const el of els) {
      if (root.contains(el)) continue;
      let n = el;
      while (n && n !== document.body && n !== document.documentElement) {
        const pos = getComputedStyle(n).position;
        if (pos === "fixed" || pos === "sticky") {
          const r = n.getBoundingClientRect();
          if (r.height > 0 && r.height < H * 0.4 && r.width >= W * 0.5) return r;
        }
        n = n.parentElement;
      }
    }
    return null;
  }
  function fixedInsets() {
    const H = window.innerHeight, W = window.innerWidth;
    let top = 0, bottom = 0;
    const t = barAt(3), b = barAt(H - 3);
    if (t) top = Math.max(top, t.bottom);
    if (b) bottom = Math.max(bottom, H - b.top);
    document.querySelectorAll("body *").forEach((el) => {      // fallback scan
      if (root.contains(el)) return;
      const cs = getComputedStyle(el);
      if (cs.position !== "fixed" && cs.position !== "sticky") return;
      if (cs.display === "none" || cs.visibility === "hidden") return;
      const r = el.getBoundingClientRect();
      if (r.width < W * 0.5 || r.height <= 0 || r.height > H * 0.4) return;
      if (r.top <= 4 && r.bottom > 0) top = Math.max(top, r.bottom);
      else if (r.bottom >= H - 4 && r.top >= H * 0.5) bottom = Math.max(bottom, H - r.top);
    });
    return { top: Math.max(top, cfg.topOffset || 0), bottom: Math.max(bottom, cfg.bottomOffset || 0) };
  }
  function place(doScroll) {
    // Pin the chat so it starts just below the fixed top bar: add space if the page left too little,
    // pull it up (negative margin) if the page left too much.
    if (!inline || !mountEl.offsetParent) return;
    const ins = fixedInsets(), need = ins.top + 8;
    const cur = parseFloat(root.getAttribute("data-pad") || "0");
    let r = win.getBoundingClientRect();
    const base = r.top + window.scrollY - cur;           // where the chat would start with no adjustment
    const pad = Math.max(-Math.max(0, base), Math.round(need - base));
    root.style.marginTop = pad + "px";
    root.style.paddingTop = "0px";
    root.setAttribute("data-pad", String(pad));
    fit();
    if (doScroll !== false) {
      r = win.getBoundingClientRect();
      const d = r.top - need;
      if (Math.abs(d) > 2) window.scrollBy(0, d);
    }
  }
  function fit() {
    if (!inline || !mountEl.offsetParent) return;
    const ins = fixedInsets();
    const h = Math.max(320, window.innerHeight - ins.top - ins.bottom - 24);
    root.style.setProperty("--shy-h", h + "px");
    win.style.scrollMarginTop = ins.top + 8 + "px";
  }
  if (inline) {
    let wasVisible = false;
    const check = () => {
      const vis = !!mountEl.offsetParent;
      if (vis) {
        fit();
        if (!wasVisible) { setTimeout(() => place(true), 60); setTimeout(() => place(true), 400); setTimeout(() => place(true), 1000); } // bring the chat fully into view
      }
      wasVisible = vis;
    };
    if (window.ResizeObserver) new ResizeObserver(check).observe(mountEl);
    window.addEventListener("resize", () => place(false));
    window.addEventListener("orientationchange", () => setTimeout(() => place(false), 250));
    if (window.visualViewport) window.visualViewport.addEventListener("resize", () => place(false));
    setTimeout(check, 300);
  }

  // Open the chat when an element with data-shyamlal-open (or your own selector) is clicked
  document.addEventListener("click", (e) => {
    const t = e.target.closest(cfg.openSelector);
    if (t && !root.contains(t)) { e.preventDefault(); e.stopPropagation(); openChat(); }
  }, true);

  // Restore earlier messages in this tab
  history.forEach((m) => addMsg(m.t, m.w, { noSave: true, err: m.e, ts: m.ts }));

  // Floating mode only: make the site's Ask navigation (go('t3')) open the chat window
  if (!inline && typeof window.go === "function" && !window.go.__shy) {
    const orig = window.go;
    window.go = function (id) {
      if (id === cfg.askTab) { openChat(); return; }
      return orig.apply(this, arguments);
    };
    window.go.__shy = true;
  }
  if (inline) openChat();

  window.Shyamlal = {
    open: openChat,
    close: closeChat,
    debug: function () {
      const r = win.getBoundingClientRect();
      return { insets: fixedInsets(), winTop: Math.round(r.top), winHeight: Math.round(r.height),
        scrollY: Math.round(window.scrollY), viewport: window.innerHeight, pad: root.getAttribute("data-pad") };
    },
  };
})();