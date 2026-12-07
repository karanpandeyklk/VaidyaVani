/* VaidyaVani UI upgrade: adds a show/hide eye button to every password field. */
(function () {
  "use strict";
  var open = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>';
  var shut = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.9 17.9A10.9 10.9 0 0 1 12 19C5 19 1 12 1 12a18.5 18.5 0 0 1 5.1-5.9M9.9 4.2A10.9 10.9 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.2 3.2M1 1l22 22"/></svg>';

  function enhance(inp) {
    if (inp.dataset.vvEye) return;
    inp.dataset.vvEye = "1";
    var wrap = document.createElement("div");
    wrap.className = "pwwrap";
    inp.parentNode.insertBefore(wrap, inp);
    wrap.appendChild(inp);
    var b = document.createElement("button");
    b.type = "button";
    b.className = "pweye";
    b.setAttribute("aria-label", "Show password");
    b.innerHTML = open;
    b.onclick = function () {
      var show = inp.type === "password";
      inp.type = show ? "text" : "password";
      b.innerHTML = show ? shut : open;
      b.setAttribute("aria-label", show ? "Hide password" : "Show password");
    };
    wrap.appendChild(b);
  }

  document.querySelectorAll("input[type=password]").forEach(enhance);

  /* more, larger floating medicine icons in the background */
  (function () {
    var bg = document.getElementById("bg");
    if (!bg || bg.dataset.vvMore) return;
    bg.dataset.vvMore = "1";
    var ic = ["💊", "💊", "💉", "🩺", "✚", "❤️", "🧬", "💊"];
    for (var i = 0; i < 14; i++) {
      var e = document.createElement("span");
      e.className = "fl big";
      e.textContent = ic[i % ic.length];
      e.style.cssText = "left:" + (Math.random() * 94) + "%;font-size:" + (34 + Math.random() * 30) +
        "px;animation-duration:" + (14 + Math.random() * 14) + "s;animation-delay:-" + (Math.random() * 24) + "s";
      bg.appendChild(e);
    }
  })();
})();

/* ======================================================================
   ABOUT PAGE: adds an "About" tab (desktop navbar) and "About developer"
   (profile menu, for phones). No changes to index.html are needed.
   >>> EDIT HERE: put the real developer details in TEAM below. <<<
   Leave a link as "" to hide its button. Add more objects to list more people.
   Optional photo: save an image as static/developer.jpg (or change the path).
   ====================================================================== */
(function () {
  "use strict";
  var TEAM = [
    {
      name: "Karan Pandey",
      role: "Full-stack & AI Developer",
      org: "JSS Academy of Technical Education, Noida",
      bio: "I built VaidyaVani to help rural patients understand their prescriptions in their own language, with voice guidance and medicine reminders.",
      photo: "/static/karan_pic.jpeg",
      skills: ["Python", "FastAPI", "JavaScript", "AI / NLP", "PWA"],
      links: {
        github: "https://github.com/karanpandeyklk",
        linkedin: "https://www.linkedin.com/in/karanpandey2777/",
        email: "karanpandey27019@gmail.com"
      }
    }
  ];
  var ABOUT = {
    text: "VaidyaVani is an AI healthcare communication assistant. It reads a photo of a prescription, explains every medicine in simple words in the patient's own language, reads it aloud, and reminds them when to take each dose. Caregivers are alerted if a dose is missed.",
    tech: ["FastAPI", "SQLAlchemy", "OpenAI vision + chat", "Web Speech (voice)", "PWA", "JWT login", "Google sign-in"],
    version: "Version 1.0"
  };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function initials(n) {
    var p = String(n).trim().split(/\s+/);
    return ((p[0] || "?")[0] + (p.length > 1 ? p[p.length - 1][0] : "")).toUpperCase();
  }
  function safeUrl(u) { return /^https?:\/\//i.test(u) ? u : ""; }

  function person(m) {
    var L = m.links || {}, btns = "";
    if (safeUrl(L.github)) btns += '<a class="abt-btn" href="' + esc(L.github) + '" target="_blank" rel="noopener">GitHub</a>';
    if (safeUrl(L.linkedin)) btns += '<a class="abt-btn" href="' + esc(L.linkedin) + '" target="_blank" rel="noopener">LinkedIn</a>';
    if (L.email) btns += '<a class="abt-btn alt" href="mailto:' + esc(L.email) + '">Email</a>';
    if (L.phone) btns += '<a class="abt-btn alt" href="tel:' + esc(L.phone) + '">Call</a>';
    return '<div class="card abt-hero"><div class="abt-photo" data-ini="' + esc(initials(m.name)) + '">' +
      (m.photo ? '<img src="' + esc(m.photo) + '" alt="Photo of ' + esc(m.name) + '">' : esc(initials(m.name))) + '</div>' +
      '<div class="abt-id"><span class="chip">Developer</span><h2>' + esc(m.name) + '</h2>' +
      '<p class="abt-role">' + esc(m.role) + (m.org ? " · " + esc(m.org) : "") + '</p>' +
      '<p class="abt-bio">' + esc(m.bio) + '</p>' +
      (m.skills && m.skills.length ? '<div>' + m.skills.map(function (s) { return '<span class="chip">' + esc(s) + '</span>'; }).join("") + '</div>' : "") +
      (btns ? '<div class="abt-links">' + btns + '</div>' : "") + '</div></div>';
  }

  function build() {
    var main = document.querySelector("main");
    if (!main || document.getElementById("t7")) return;
    var sec = document.createElement("div");
    sec.id = "t7"; sec.className = "sec hide";
    sec.innerHTML = '<div class="abt">' + TEAM.map(person).join("") +
      '<div class="card"><h3>About VaidyaVani</h3><p style="margin:0 0 12px">' + esc(ABOUT.text) + '</p>' +
      '<div>' + ABOUT.tech.map(function (t) { return '<span class="chip">' + esc(t) + '</span>'; }).join("") + '</div>' +
      '<p class="fine">' + esc(ABOUT.version) + ' · It explains prescriptions and does not replace your doctor.</p></div></div>';
    main.appendChild(sec);
    sec.querySelectorAll(".abt-photo img").forEach(function (img) {
      img.onerror = function () { this.parentNode.textContent = this.parentNode.getAttribute("data-ini"); };
    });
  }

  function addNav() {
    var tn = document.getElementById("tnav");
    if (tn && !tn.querySelector('[data-t="t7"]')) {
      var b = document.createElement("button");
      b.dataset.t = "t7"; b.textContent = "👤 About";
      b.onclick = function () { window.go("t7"); };
      tn.appendChild(b);
    }
    var mn = document.getElementById("menu");
    if (mn && !mn.querySelector("[data-about]")) {
      var m = document.createElement("button");
      m.dataset.about = "1"; m.textContent = "👤 About developer";
      m.onclick = function () { window.go("t7"); };
      mn.insertBefore(m, mn.querySelector(".out"));
    }
    var hr = document.querySelector("header.top .hr"), me = hr && hr.querySelector(".me");
    if (hr && me && !hr.querySelector("[data-about-btn]")) {
      var h = document.createElement("button");
      h.className = "bell"; h.dataset.aboutBtn = "1";
      h.title = "About the developer"; h.setAttribute("aria-label", "About the developer");
      h.textContent = "ℹ️";
      h.onclick = function () { window.go("t7"); };
      hr.insertBefore(h, me);
    }
  }

  if (typeof window.go !== "function") return;
  var origGo = window.go;
  window.go = function (t) {
    var r = origGo.apply(this, arguments);
    var s = document.getElementById("t7");
    if (s) s.classList.toggle("hide", t !== "t7");
    return r;
  };
  if (typeof window.buildNav === "function") {
    var origNav = window.buildNav;
    window.buildNav = function () { var r = origNav.apply(this, arguments); addNav(); return r; };
  }
  build(); addNav();
})();