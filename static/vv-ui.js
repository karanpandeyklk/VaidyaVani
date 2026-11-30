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
})();