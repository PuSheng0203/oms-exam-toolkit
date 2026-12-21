function () {
    function visible(el) {
        if (!el) return false;
        var r = el.getBoundingClientRect();
        if (r.width <= 0 || r.height <= 0) return false;
        var s = getComputedStyle(el);
        return s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0';
    }
    function textOf(el) {
        return ((el.innerText || el.textContent || el.value || '') + '').trim();
    }
    function center(el) {
        var r = el.getBoundingClientRect();
        return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
    }
    function labelOfInput(el) {
        var t = '';
        if (el.id) {
            try {
                var l = document.querySelector('label[for="' + CSS.escape(el.id) + '"]');
                if (l) t = textOf(l);
            } catch (e) {}
        }
        if (!t) {
            var p = el.closest('label');
            if (p) t = textOf(p);
        }
        if (!t && el.parentElement) t = textOf(el.parentElement);
        return t;
    }
    function letterOf(t) {
        var m = /^([A-Ha-h])[\.、．\)）:：\s]/.exec(t || '');
        return m ? m[1].toUpperCase() : null;
    }
    function buttonList() {
        var arr = [];
        Array.prototype.forEach.call(document.querySelectorAll('button, a, [role=button], input[type=button], input[type=submit]'), function (el) {
            if (!visible(el)) return;
            var t = textOf(el);
            if (!t) return;
            var c = center(el);
            arr.push({ text: t.slice(0, 100), x: c.x, y: c.y, disabled: !!el.disabled, tag: el.tagName, cls: (el.className || '').toString().slice(0, 120) });
        });
        return arr;
    }
    function findBtn(buttons, re) {
        for (var i = 0; i < buttons.length; i++) {
            if (!buttons[i].disabled && re.test(buttons[i].text)) return buttons[i];
        }
        return null;
    }

    // ---------- PTA OMS 专用结构 ----------
    var ptaInputs = Array.prototype.slice.call(document.querySelectorAll('[data-e2e="problemAnswerOptions"] input[type=radio], [data-e2e="problemAnswerOptions"] input[type=checkbox]'));
    if (ptaInputs.length) {
        // 按 name 分组，支持一页多题
        var groups = {};
        ptaInputs.forEach(function (el) {
            if (!visible(el)) return;
            (groups[el.name] = groups[el.name] || []).push(el);
        });
        var names = Object.keys(groups);
        if (names.length) {
            var qs = names.map(function (name) {
                var opts = groups[name].map(function (el) {
                    var label = null;
                    try { label = document.querySelector('label[for="' + CSS.escape(el.id) + '"]'); } catch (e) {}
                    var t = label ? textOf(label) : labelOfInput(el);
                    var c = center(label || el);
                    var key = (el.id || '').split('-').pop().toUpperCase();
                    if (key === 'TRUE') key = 'T';
                    else if (key === 'FALSE') key = 'F';
                    else if (!/^[A-H]$/.test(key)) key = letterOf(t) || key;
                    return {
                        key: key,
                        text: t,
                        x: c.x,
                        y: c.y,
                        kind: el.type,
                        checked: !!el.checked,
                        disabled: !!el.disabled,
                        id: el.id || '',
                        name: el.name || ''
                    };
                });
                var container = document.getElementById(name);
                var qtext = '';
                if (container) {
                    var clone = container.cloneNode(true);
                    var optBox = clone.querySelector('[data-e2e="problemAnswerOptions"]');
                    if (optBox) optBox.remove();
                    qtext = (clone.innerText || clone.textContent || '').trim();
                }
                return { id: name, question: qtext, options: opts };
            });
            var buttons = buttonList();
            return {
                url: location.href,
                title: document.title,
                mode: 'pta',
                page_text: (document.body ? document.body.innerText : '').slice(0, 4000),
                question: qs[0].question,
                options: qs[0].options,
                questions: qs,
                next: findBtn(buttons, /下一题|下一道|下一步|下一页/),
                prev: findBtn(buttons, /上一题|上一道/),
                save: findBtn(buttons, /保存/),
                submit: findBtn(buttons, /提交|交卷|完成考试|结束考试/),
                buttons: buttons.slice(0, 80)
            };
        }
    }

    // ---------- 通用回退 ----------
    var opts = [];
    Array.prototype.forEach.call(document.querySelectorAll('input[type=radio], input[type=checkbox]'), function (el) {
        if (!visible(el)) return;
        var label = labelOfInput(el);
        var c = center(el);
        opts.push({
            key: letterOf(label) || String.fromCharCode(65 + opts.length),
            text: label,
            x: c.x,
            y: c.y,
            kind: el.type,
            checked: !!el.checked,
            disabled: !!el.disabled
        });
    });
    if (!opts.length) {
        var seen2 = {};
        Array.prototype.forEach.call(document.querySelectorAll('button, label, div, span, li'), function (el) {
            if (!visible(el)) return;
            var t = textOf(el);
            if (t.length <= 6 && /^(正确|错误|对|错|是|否|True|False)$/i.test(t)) {
                if (seen2[t]) return;
                seen2[t] = 1;
                var c = center(el);
                opts.push({
                    key: String.fromCharCode(65 + opts.length),
                    text: t,
                    x: c.x,
                    y: c.y,
                    kind: 'judge',
                    checked: false,
                    disabled: !!el.disabled
                });
            }
        });
    }
    if (!opts.length) {
        var seen = {};
        Array.prototype.forEach.call(document.querySelectorAll('div, li, label, span, p'), function (el) {
            if (!visible(el)) return;
            var t = textOf(el);
            if (t.length < 400 && /^[A-Ha-h][\.、．\)）:：]/.test(t)) {
                var k = t.slice(0, 100);
                if (seen[k]) return;
                seen[k] = 1;
                var c = center(el);
                opts.push({ key: t[0].toUpperCase(), text: t.slice(0, 500), x: c.x, y: c.y, kind: 'text', checked: false, disabled: false });
            }
        });
    }
    var buttons = buttonList();
    return {
        url: location.href,
        title: document.title,
        mode: 'generic',
        page_text: (document.body ? document.body.innerText : '').slice(0, 4000),
        question: (document.body ? document.body.innerText : '').slice(0, 8000),
        options: opts,
        next: findBtn(buttons, /下一题|下一道|下一步|下一页/),
        prev: findBtn(buttons, /上一题|上一道/),
        save: findBtn(buttons, /保存/),
        submit: findBtn(buttons, /提交|交卷|完成考试|结束考试/),
        buttons: buttons.slice(0, 80)
    };
}
