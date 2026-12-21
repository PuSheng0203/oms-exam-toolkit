/* 在页面脚本之前运行：弱化焦点/可见性类反作弊信号 + 页面内兜底自动切题 */
(function () {
    try {
        Document.prototype.hasFocus = function () { return true; };
        try { if (window.document && window.document.hasFocus) window.document.hasFocus = function () { return true; }; } catch (e) {}
        try {
            Object.defineProperty(Document.prototype, 'hidden', { get: function () { return false; }, configurable: true });
            Object.defineProperty(Document.prototype, 'visibilityState', { get: function () { return 'visible'; }, configurable: true });
            Object.defineProperty(Document.prototype, 'webkitHidden', { get: function () { return false; }, configurable: true });
            Object.defineProperty(Document.prototype, 'webkitVisibilityState', { get: function () { return 'visible'; }, configurable: true });
        } catch (e) {}
        function swallow(e) { try { e.stopImmediatePropagation(); } catch (x) {} }
        ['blur', 'visibilitychange', 'webkitvisibilitychange', 'fullscreenchange', 'webkitfullscreenchange']
            .forEach(function (name) {
                try { window.addEventListener(name, swallow, true); } catch (e) {}
                try { document.addEventListener(name, swallow, true); } catch (e) {}
            });
        try { Object.defineProperty(Navigator.prototype, 'webdriver', { get: function () { return false; }, configurable: true }); } catch (e) {}
    } catch (e) {}

    // ---------- 自动切题（页面内兜底，只在页面自己切题后工作） ----------
    var state = { id: '', t: 0, clicks: [] };
    function curId() {
        var el = document.querySelector('[id^="input-radio-option-"], [id^="input-checkbox-option-"]');
        return el ? (el.name || el.id || '') : '';
    }
    function allAnswered() {
        var inputs = document.querySelectorAll('[data-e2e="problemAnswerOptions"] input[type=radio], [data-e2e="problemAnswerOptions"] input[type=checkbox]');
        if (!inputs.length) return false;
        var groups = {};
        for (var i = 0; i < inputs.length; i++) {
            var el = inputs[i];
            if (!el.offsetParent && getComputedStyle(el).display === 'none') continue;
            (groups[el.name] = groups[el.name] || []).push(el);
        }
        var names = Object.keys(groups);
        if (!names.length) return false;
        for (var j = 0; j < names.length; j++) {
            if (!groups[names[j]].some(function (e) { return e.checked; })) return false;
        }
        return true;
    }
    function findNext() {
        var btns = document.querySelectorAll('button, a, [role=button]');
        for (var i = 0; i < btns.length; i++) {
            var b = btns[i];
            var t = (b.innerText || '').trim();
            if (t === '下一题' || t === '下一道题' || t === '下一页') return b;
        }
        return null;
    }
    function tick() {
        try {
            var id = curId();
            if (!id) { state.id = ''; return; }
            var now = Date.now();
            if (id !== state.id) { state.id = id; state.t = now; state.clicks = []; return; }
            // 页面已经在这道题上停留超过 10 秒，且所有选项都选了，才尝试点下一题
            if (now - state.t < 10000) return;
            if (!allAnswered()) return;
            if (state.clicks.length >= 3) return;
            if (state.clicks.length && now - state.clicks[state.clicks.length - 1] < 15000) return;
            var btn = findNext();
            if (!btn) return;
            state.clicks.push(now);
            btn.click();
        } catch (e) {}
    }
    setInterval(tick, 3000);
    console.log('[stealth] installed');
})();
