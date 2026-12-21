(function () {
  'use strict';

  var params = new URLSearchParams(location.search);
  var CFG = {
    layout: params.get('layout') === 'multi' ? 'multi' : 'single',
    perPage: Math.max(1, parseInt(params.get('perpage') || '4', 10) || 4),
    autoSwitch: (params.get('autoswitch') === 'save' || params.get('autoswitch') === 'option') ? params.get('autoswitch') : 'off',
    rateLimit: params.get('ratelimit') === '1',
    repeatGuard: params.get('repeatguard') !== '0'
  };

  var state = {
    bank: [],
    pages: [],
    page: 0,
    answers: {},        // qid -> [key, ...]
    saved: {},          // qid -> [key, ...] 已成功保存的快照
    pageSaved: {},      // pageIndex -> true
    lastSubmitted: {},  // pageIndex -> 上一次成功提交的签名
    rateLimitTriggered: false,
    rateLimitUntil: 0,
    finished: false,
    score: null,
    details: []
  };

  var examEl = document.getElementById('exam');
  var statusEl = document.getElementById('status');
  var toastEl = document.getElementById('toast');
  var bannerEl = document.getElementById('banner');
  var resultEl = document.getElementById('result');
  var nextBtn = document.getElementById('btnNext');
  var prevBtn = document.getElementById('btnPrev');
  var saveBtn = document.getElementById('btnSave');
  var submitBtn = document.getElementById('btnSubmit');
  var resetBtn = document.getElementById('btnReset');
  var autoSwitchEl = document.getElementById('autoSwitch');

  var toastTimer = null;
  var bannerTimer = null;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function toast(text, kind) {
    toastEl.textContent = text;
    toastEl.className = 'toast show ' + (kind || '');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toastEl.className = 'toast';
      toastEl.textContent = '';
    }, 2600);
  }

  function showBanner(text, ms) {
    bannerEl.textContent = text;
    bannerEl.hidden = false;
    if (bannerTimer) clearTimeout(bannerTimer);
    bannerTimer = setTimeout(function () {
      bannerEl.hidden = true;
      bannerEl.textContent = '';
    }, ms);
  }

  function inputId(q, key) {
    var kind = q.type === 'multi' ? 'checkbox' : 'radio';
    return 'input-' + kind + '-option-' + q.id + '-' + key;
  }

  function typeLabel(type) {
    if (type === 'multi') return '多选题';
    if (type.indexOf('judge') === 0) return '判断题';
    return '单选题';
  }

  function optionKeyLabel(key) {
    if (key === 'TRUE' || key === 'T') return 'T';
    if (key === 'FALSE' || key === 'F') return 'F';
    return key;
  }

  function questionHtml(q, index) {
    var kind = q.type === 'multi' ? 'checkbox' : 'radio';
    var current = state.answers[q.id] || [];
    var opts = (q.options || []).map(function (o) {
      var id = inputId(q, o.key);
      var checked = current.indexOf(o.key) >= 0 ? ' checked' : '';
      return '<label class="option" for="' + esc(id) + '">' +
        '<input type="' + kind + '" id="' + esc(id) + '" name="' + esc(q.id) + '" value="' + esc(o.key) + '"' + checked + '>' +
        '<span class="opt-key">' + esc(optionKeyLabel(o.key)) + '</span>' +
        '<span class="opt-text">' + esc(o.text) + '</span>' +
        '</label>';
    }).join('');
    return '<section class="question" id="' + esc(q.id) + '" data-type="' + esc(q.type) + '">' +
      '<div class="q-head">' +
        '<span class="q-no">第 ' + (index + 1) + ' 题</span>' +
        '<span class="q-type">' + typeLabel(q.type) + '</span>' +
        '<span class="q-score">' + (q.score || 0) + ' 分</span>' +
      '</div>' +
      '<div class="q-stem">' + esc(q.stem) + '</div>' +
      '<div class="q-options" data-e2e="problemAnswerOptions">' + opts + '</div>' +
    '</section>';
  }

  function pageIds() {
    return (state.pages[state.page] || []).map(function (q) { return q.id; });
  }

  function signature() {
    return JSON.stringify(pageIds().map(function (id) {
      return [id, (state.answers[id] || []).slice().sort()];
    }));
  }

  function pageHasAnswer() {
    return pageIds().some(function (id) { return (state.answers[id] || []).length > 0; });
  }

  function savedCount() {
    return Object.keys(state.saved).filter(function (k) { return (state.saved[k] || []).length > 0; }).length;
  }

  function renderStatus() {
    statusEl.textContent = '第 ' + (state.page + 1) + ' / ' + state.pages.length + ' 页 · 共 ' +
      state.bank.length + ' 题 · 已保存 ' + savedCount() + ' 题 · 自动切题：' +
      (CFG.autoSwitch === 'off' ? '关' : (CFG.autoSwitch === 'save' ? '保存后' : '选项后'));
  }

  function renderPage() {
    var qs = state.pages[state.page] || [];
    examEl.innerHTML = qs.map(function (q) { return questionHtml(q, state.bank.indexOf(q)); }).join('');
    var last = state.page === state.pages.length - 1;
    nextBtn.hidden = last;
    nextBtn.disabled = last;
    submitBtn.disabled = !last || state.finished;
    prevBtn.disabled = state.page === 0;
    renderStatus();
    window.scrollTo(0, 0);
  }

  function savePage(silent) {
    var now = Date.now();
    if (CFG.rateLimit && state.rateLimitTriggered && now < state.rateLimitUntil) {
      if (!silent) toast('操作太频繁，请稍后再试', 'warn');
      return false;
    }
    if (CFG.rateLimit && !state.rateLimitTriggered) {
      state.rateLimitTriggered = true;
      state.rateLimitUntil = now + 8000;
      showBanner('您访问得太快，请稍后再试', 8000);
      return false;
    }
    if (!pageHasAnswer()) {
      if (!silent) toast('请先选择答案', 'warn');
      return false;
    }
    var sig = signature();
    if (CFG.repeatGuard && state.lastSubmitted[state.page] === sig) {
      if (!silent) toast('不可提交与上次提交完全一样的答案', 'warn');
      return false;
    }
    state.lastSubmitted[state.page] = sig;
    pageIds().forEach(function (id) {
      state.saved[id] = (state.answers[id] || []).slice().sort();
    });
    state.pageSaved[state.page] = true;
    if (!silent) toast('已保存', 'ok');
    renderStatus();
    return true;
  }

  function advance(silent) {
    if (state.page < state.pages.length - 1) {
      state.page += 1;
      renderPage();
    } else if (!silent) {
      toast('已经是最后一题', 'warn');
    }
  }

  function isSingleRadioPage() {
    var qs = state.pages[state.page] || [];
    return qs.length === 1 && qs[0].type !== 'multi';
  }

  function afterSaved() {
    if (CFG.autoSwitch === 'save' && state.page < state.pages.length - 1) {
      setTimeout(function () {
        if (state.page < state.pages.length - 1) advance();
      }, 600);
    }
  }

  function goNext() {
    if (state.finished) return;
    if (state.pageSaved[state.page]) {
      advance();
      return;
    }
    if (savePage(false)) advance();
  }

  function submitExam() {
    if (state.finished) return;
    if (!state.pageSaved[state.page] && !savePage(false)) return;
    state.details = state.bank.map(function (q) {
      var given = (state.answers[q.id] || []).slice().sort();
      var expect = (q.answer || []).slice().sort();
      var ok = given.length === expect.length && given.every(function (v, i) { return v === expect[i]; });
      return { id: q.id, stem: q.stem, given: given, expect: expect, ok: ok };
    });
    state.score = state.details.filter(function (d) { return d.ok; }).length;
    state.finished = true;
    renderResult();
    renderPage();
  }

  function renderResult() {
    var rows = state.details.map(function (d, i) {
      return '<li class="' + (d.ok ? 'ok' : 'bad') + '">' +
        '<span class="r-no">第 ' + (i + 1) + ' 题</span>' +
        '<span class="r-mark">' + (d.ok ? '✓' : '✗') + '</span>' +
        '<span class="r-ans">作答：' + esc(d.given.join(',') || '未作答') + '　标准：' + esc(d.expect.join(',')) + '</span>' +
      '</li>';
    }).join('');
    resultEl.innerHTML = '<div class="result-head">测试完成 · 得分 ' + state.score + ' / ' + state.bank.length + '</div>' +
      '<ol class="result-list">' + rows + '</ol>';
    resultEl.hidden = false;
    resultEl.scrollIntoView({ block: 'start' });
  }

  // ---------- 事件 ----------
  examEl.addEventListener('change', function (e) {
    var t = e.target;
    if (!t || (t.type !== 'radio' && t.type !== 'checkbox')) return;
    var qid = t.name;
    if (t.type === 'radio') {
      state.answers[qid] = [t.value];
    } else {
      var cur = (state.answers[qid] || []).slice();
      if (t.checked) {
        if (cur.indexOf(t.value) < 0) cur.push(t.value);
      } else {
        cur = cur.filter(function (v) { return v !== t.value; });
      }
      state.answers[qid] = cur.sort();
    }
    state.pageSaved[state.page] = false;
    renderStatus();
    if (CFG.autoSwitch === 'option' && isSingleRadioPage()) {
      setTimeout(function () {
        if (savePage(true)) advance(true);
      }, 250);
    }
  });

  saveBtn.addEventListener('click', function () {
    if (state.finished) return;
    if (savePage(false)) afterSaved();
  });

  nextBtn.addEventListener('click', goNext);
  prevBtn.addEventListener('click', function () {
    if (state.finished) return;
    if (state.page > 0) {
      state.page -= 1;
      renderPage();
    }
  });
  submitBtn.addEventListener('click', submitExam);
  resetBtn.addEventListener('click', function () { location.reload(); });

  autoSwitchEl.checked = CFG.autoSwitch !== 'off';
  autoSwitchEl.addEventListener('change', function () {
    CFG.autoSwitch = autoSwitchEl.checked ? 'save' : 'off';
    renderStatus();
  });

  // ---------- 供 verify_result.py 读取 ----------
  window.__mockExam = {
    getState: function () {
      var answered = Object.keys(state.answers).filter(function (k) { return (state.answers[k] || []).length > 0; }).length;
      return {
        layout: CFG.layout,
        autoSwitch: CFG.autoSwitch,
        rateLimit: CFG.rateLimit,
        repeatGuard: CFG.repeatGuard,
        page: state.page,
        pages: state.pages.length,
        total: state.bank.length,
        answered: answered,
        saved: savedCount(),
        finished: state.finished,
        score: state.score,
        details: state.details
      };
    }
  };

  // ---------- 启动 ----------
  fetch('questions.json', { cache: 'no-store' })
    .then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    })
    .then(function (data) {
      state.bank = data.questions || data || [];
      state.pages = [];
      if (CFG.layout === 'multi') {
        for (var i = 0; i < state.bank.length; i += CFG.perPage) {
          state.pages.push(state.bank.slice(i, i + CFG.perPage));
        }
      } else {
        state.bank.forEach(function (q) { state.pages.push([q]); });
      }
      renderPage();
    })
    .catch(function (err) {
      examEl.innerHTML = '<div class="error">题库加载失败：' + esc(err.message) +
        '<br>请先运行 <code>python mock_ai.py --port 18010</code>，再访问 <code>http://127.0.0.1:18010/index.html</code>，不要直接双击打开本文件。</div>';
    });
})();
