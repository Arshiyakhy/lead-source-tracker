(function (root) {
  var FIRST = "first_source";
  var LAST = "last_source";
  var DAYS = 90;

  // ---------- pure logic (tested by tests/run_golden.py) ----------

  // Where did this visit come from? utm_source beats the referrer.
  // A referrer from our own site is just navigation, so it counts as no source.
  function detectSource(search, referrer, ownHost) {
    var utm = "";
    try { utm = (new URLSearchParams(search || "").get("utm_source") || "").trim().toLowerCase(); } catch (e) {}
    if (utm) return utm;
    if (referrer) {
      try {
        var host = new URL(referrer).hostname.toLowerCase();
        var own = (ownHost || "").toLowerCase().replace(/^www\./, "");
        if (own && host.replace(/^www\./, "") === own) return "direct";
        return host;
      } catch (e) {}
    }
    return "direct";
  }

  // Decide the two values we remember.
  // first = the visit that found us. "direct" means unknown, so a real source can replace it.
  // last  = the most recent real source. A direct visit never overwrites it.
  function nextTouches(existingFirst, existingLast, current) {
    var cur = (current || "direct").toLowerCase();
    var real = cur !== "direct";
    var first = existingFirst || cur;
    if (first === "direct" && real) first = cur;
    var last = real ? cur : (existingLast || "direct");
    return { first: first, last: last };
  }

  // ---------- browser wiring ----------

  function cookieStore() {
    return {
      get: function (k) {
        var m = document.cookie.match(new RegExp("(?:^|; )" + k + "=([^;]*)"));
        return m ? decodeURIComponent(m[1]) : null;
      },
      set: function (k, v) {
        document.cookie = k + "=" + encodeURIComponent(v) + "; max-age=" + DAYS * 86400 + "; path=/; SameSite=Lax";
      }
    };
  }

  // Before the visitor accepts, we only keep values for this tab session.
  function sessionStore() {
    return {
      get: function (k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } },
      set: function (k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} }
    };
  }

  function fill(first, last) {
    document.getElementById("detected_source").value = first || "";
    document.getElementById("last_source").value = last || "";
  }

  function apply(store, current) {
    var t = nextTouches(store.get(FIRST), store.get(LAST), current);
    store.set(FIRST, t.first);
    store.set(LAST, t.last);
    fill(t.first, t.last);
  }

  function readConsent() {
    try { return localStorage.getItem("tracking_consent"); } catch (e) { return null; }
  }
  function saveConsent(v) {
    try { localStorage.setItem("tracking_consent", v); } catch (e) {}
  }

  function run() {
    var current = detectSource(location.search, document.referrer, location.hostname);
    var consent = readConsent();

    if (consent === "no") { fill("", ""); return; }

    var session = sessionStore();
    var cookies = cookieStore();
    apply(consent === "yes" ? cookies : session, current);

    if (consent === null) {
      var banner = document.getElementById("consent-banner");
      banner.style.display = "block";
      document.getElementById("consent-accept").onclick = function () {
        saveConsent("yes");
        // move what we learned this session into the long lasting cookies
        apply(cookies, session.get(FIRST));
        apply(cookies, session.get(LAST));
        banner.style.display = "none";
      };
      document.getElementById("consent-decline").onclick = function () {
        saveConsent("no");
        try { sessionStorage.removeItem(FIRST); sessionStorage.removeItem(LAST); } catch (e) {}
        fill("", "");
        banner.style.display = "none";
      };
    }
  }

  var api = { detectSource: detectSource, nextTouches: nextTouches, run: run };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Tracker = api;
})(typeof window !== "undefined" ? window : this);
