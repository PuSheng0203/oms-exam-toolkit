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
        if (!t && el.parentElement) {
            t = textOf(el.parentElement).slice(0, 200);
        }
        return t.slice(0, 300);
    }
    var out = {
        url: location.href,
        title: document.title,
        text: (document.body ? document.body.innerText : '').slice(0, 8000),
        inputs: [],
        buttons: [],
        optionCandidates: [],
        iframes: []
    };
    Array.prototype.forEach.call(document.querySelectorAll('input, textarea, select'), function (el) {
        if (!visible(el)) return;
        out.inputs.push({
            tag: el.tagName,
            type: el.type || '',
            id: el.id || '',
            name: el.name || '',
            value: (el.value || '').slice(0, 200),
            checked: !!el.checked,
            placeholder: el.placeholder || '',
            label: labelOfInput(el)
        });
    });
    Array.prototype.forEach.call(document.querySelectorAll('button, a, [role=button], input[type=button], input[type=submit]'), function (el) {
        if (!visible(el)) return;
        var t = textOf(el);
        if (!t) return;
        out.buttons.push({
            tag: el.tagName,
            type: el.type || '',
            id: el.id || '',
            cls: (el.className || '').toString().slice(0, 120),
            text: t.slice(0, 100),
            disabled: !!el.disabled
        });
    });
    Array.prototype.forEach.call(document.querySelectorAll('div, li, label, span, p'), function (el) {
        if (!visible(el)) return;
        var t = textOf(el);
        if (t.length < 200 && /^[A-Ha-h][\.、．\)）:：]/.test(t)) {
            out.optionCandidates.push({
                tag: el.tagName,
                cls: (el.className || '').toString().slice(0, 120),
                text: t.slice(0, 150)
            });
        }
    });
    out.optionCandidates = out.optionCandidates.slice(0, 80);
    Array.prototype.forEach.call(document.querySelectorAll('iframe'), function (f) {
        out.iframes.push(f.src || '(srcdoc)');
    });
    return out;
}
