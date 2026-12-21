/*
 * OMSClient 反监控 Hook（Frida）
 *
 * 目标：拦截 Qt6WebSockets 发出的 ClientMessage 二进制帧，
 * 把 command == REPORT(4) 且 AlertType 属于监控事件的帧改写成
 * 空命令（command=0, UNKNOWN_COMMAND），服务端会忽略，从而不上报。
 *
 * 说明：
 *  - ClientMessage: field 1 = command (enum), field 5 = report_request
 *  - ClientReportRequest: field 1 = type (AlertType), field 2 = description, field 3 = attachment
 *  - AlertType: 5 DISK_EVENT, 6 PROCESS_EVENT, 7 SCREENSHOT_EVENT,
 *              8 REQUIRED_EVENT, 9 NETWORK_PORT_EVENT, 10 NETWORK_CONNECTION_EVENT
 */
var CONFIG = __CONFIG__;

function log(msg) {
    send({ type: 'log', msg: msg });
}

function bytesToHex(u8) {
    var s = '';
    for (var i = 0; i < u8.length; i++) {
        s += ('0' + u8[i].toString(16)).slice(-2);
    }
    return s;
}

function hexToBytes(hex) {
    var out = new Uint8Array(hex.length / 2);
    for (var i = 0; i < out.length; i++) {
        out[i] = parseInt(hex.substr(i * 2, 2), 16);
    }
    return out;
}

function readVarint(b, p) {
    var res = 0, shift = 0;
    while (p < b.length) {
        var x = b[p++];
        res += (x & 0x7f) * Math.pow(2, shift);
        if ((x & 0x80) === 0) return [res, p];
        shift += 7;
        if (shift > 56) return null;
    }
    return null;
}

function utf8Decode(b, start, len) {
    var s = '', i = start, end = Math.min(start + len, b.length);
    while (i < end) {
        var c = b[i++];
        if (c < 0x80) {
            s += String.fromCharCode(c);
        } else if (c >= 0xC0 && c < 0xE0 && i < end) {
            var c2 = b[i++];
            s += String.fromCharCode(((c & 0x1F) << 6) | (c2 & 0x3F));
        } else if (c >= 0xE0 && c < 0xF0 && i + 1 < end) {
            var c2 = b[i++], c3 = b[i++];
            s += String.fromCharCode(((c & 0x0F) << 12) | ((c2 & 0x3F) << 6) | (c3 & 0x3F));
        } else if (c >= 0xF0 && i + 2 < end) {
            var c2 = b[i++], c3 = b[i++], c4 = b[i++];
            var cp = ((c & 0x07) << 18) | ((c2 & 0x3F) << 12) | ((c3 & 0x3F) << 6) | (c4 & 0x3F);
            cp -= 0x10000;
            s += String.fromCharCode(0xD800 + (cp >> 10), 0xDC00 + (cp & 0x3FF));
        } else {
            s += '?';
        }
    }
    return s;
}

function parseReport(b) {
    var p = 0, type = null, desc = null, attach = null;
    while (p < b.length) {
        var t = readVarint(b, p);
        if (!t) break;
        var tag = t[0], p2 = t[1];
        var field = Math.floor(tag / 8), wire = tag & 7;
        if (wire === 0) {
            var v = readVarint(b, p2);
            if (!v) break;
            if (field === 1) type = v[0];
            p = v[1];
        } else if (wire === 2) {
            var l = readVarint(b, p2);
            if (!l) break;
            var len = l[0], start = l[1];
            if (start + len > b.length) break;
            if (field === 2 || field === 3) {
                try {
                    var s = utf8Decode(b, start, len);
                    if (s.length > 300) s = s.slice(0, 300);
                    if (field === 2) desc = s; else attach = s;
                } catch (e) {}
            }
            p = start + len;
        } else if (wire === 1) {
            p = p2 + 8;
        } else if (wire === 5) {
            p = p2 + 4;
        } else {
            break;
        }
    }
    return { type: type, desc: desc, attach: attach };
}

function parseClientMessage(b) {
    var p = 0, cmd = null, reportType = null, reportDesc = null;
    while (p < b.length) {
        var t = readVarint(b, p);
        if (!t) break;
        var tag = t[0], p2 = t[1];
        var field = Math.floor(tag / 8), wire = tag & 7;
        if (wire === 0) {
            var v = readVarint(b, p2);
            if (!v) break;
            if (field === 1) cmd = v[0];
            p = v[1];
        } else if (wire === 2) {
            var l = readVarint(b, p2);
            if (!l) break;
            var len = l[0], start = l[1];
            if (start + len > b.length) break;
            if (field === 5) {
                var sub = b.slice(start, start + len);
                var r = parseReport(sub);
                if (r.type !== null) reportType = r.type;
                if (r.desc !== null) reportDesc = r.desc;
            }
            p = start + len;
        } else if (wire === 1) {
            p = p2 + 8;
        } else if (wire === 5) {
            p = p2 + 4;
        } else {
            break;
        }
    }
    return { cmd: cmd, reportType: reportType, reportDesc: reportDesc };
}

function shouldDrop(info) {
    if (info.cmd === null) return false;
    if (CONFIG.dropCommands && CONFIG.dropCommands.indexOf(info.cmd) >= 0) return true;
    if (info.cmd !== 4) return false;              // 只处理 REPORT
    if (CONFIG.dropAllReports) return true;
    // 可选：保留“实时截图”，只丢弃“多个显示器”等环境类 SCREENSHOT_EVENT
    if (CONFIG.keepScreenshots && info.reportType === 7 &&
        info.reportDesc && info.reportDesc.indexOf('显示器') < 0) {
        return false;
    }
    if (info.reportType === null) return true;     // 解析不出类型时也丢弃
    return CONFIG.dropTypes.indexOf(info.reportType) >= 0;
}

function neutralise(qba) {
    // 把 ClientMessage 改写成 command=0 (UNKNOWN_COMMAND) 的两字节消息
    var ptr = qba.add(8).readPointer();
    var size = qba.add(16).readS64().toNumber();
    if (size < 2 || ptr.isNull()) return false;
    ptr.writeU8(0x08);
    ptr.add(1).writeU8(0x00);
    qba.add(16).writeS64(2);
    return true;
}

var hooked = false;

function hookModule(mod) {
    if (hooked) return;
    hooked = true;

    var sendBin = mod.getExportByName('?sendBinaryMessage@QWebSocket@@QEAA_JAEBVQByteArray@@@Z');
    var sendText = mod.getExportByName('?sendTextMessage@QWebSocket@@QEAA_JAEBVQString@@@Z');
    var recvBin = mod.getExportByName('?binaryMessageReceived@QWebSocket@@QEAAXAEBVQByteArray@@@Z');

    Interceptor.attach(sendBin, {
        onEnter: function (args) {
            try {
                var qba = args[1];
                var ptr = qba.add(8).readPointer();
                var size = qba.add(16).readS64().toNumber();
                if (size <= 0 || size > 1024 * 1024) return;
                var u8 = new Uint8Array(ptr.readByteArray(size));
                var info = parseClientMessage(u8);
                if (CONFIG.verbose) {
                    log('[WS-BIN] cmd=' + info.cmd + ' reportType=' + info.reportType +
                        (info.reportDesc ? ' desc=' + info.reportDesc : ''));
                }
                if (shouldDrop(info)) {
                    var ok = neutralise(qba);
                    log('[DROP] cmd=' + info.cmd + ' reportType=' + info.reportType + ' -> neutralised=' + ok +
                        (info.reportDesc ? ' desc=' + info.reportDesc : ''));
                }
            } catch (e) {
                log('[ERR] sendBinary hook: ' + e);
            }
        }
    });

    Interceptor.attach(sendText, {
        onEnter: function (args) {
            try {
                // QString 布局: [0]=d, [8]=ptr, [16]=size
                var qs = args[1];
                var ptr = qs.add(8).readPointer();
                var size = qs.add(16).readS64().toNumber();
                if (size > 0 && size < 100000) {
                    var s = ptr.readUtf16String(size);
                    if (CONFIG.verbose) log('[WS-TXT] ' + s.slice(0, 300));
                    // 文本消息一般不走 ClientMessage；如包含 report_request 则同样丢弃
                    if (s.indexOf('report_request') >= 0) {
                        var qba = args[1];
                        // 无法直接改写 QString 为二进制，置空
                        qba.add(16).writeS64(0);
                        log('[DROP] TEXT report neutralised');
                    }
                }
            } catch (e) {}
        }
    });

    // 监听服务端下发的二进制消息，便于判断闪退/关闭是不是服务端命令导致
    if (recvBin) {
        Interceptor.attach(recvBin, {
            onEnter: function (args) {
                try {
                    var qba = args[1];
                    var ptr = qba.add(8).readPointer();
                    var size = qba.add(16).readS64().toNumber();
                    if (size <= 0 || size > 1024 * 1024) return;
                    var u8 = new Uint8Array(ptr.readByteArray(size));
                    var t = readVarint(u8, 0);
                    if (!t) return;
                    var tag = t[0], p2 = t[1];
                    var field = Math.floor(tag / 8), wire = tag & 7;
                    if (field === 1 && wire === 0) {
                        var v = readVarint(u8, p2);
                        if (v) {
                            var cmd = v[0];
                            if (cmd === 6) log('[WS-RECV] SERVER CLOSE cmd=6');
                            else if (cmd === 5) log('[WS-RECV] SERVER RESTART cmd=5');
                            else if (CONFIG.verbose) log('[WS-RECV] cmd=' + cmd);
                        }
                    }
                } catch (e) {}
            }
        });
    }

    log('WebSocket hooks installed');
}

function tryHook() {
    var mods = Process.enumerateModules();
    var mod = null;
    for (var i = 0; i < mods.length; i++) {
        if (mods[i].name.toLowerCase() === 'qt6websockets.dll') { mod = mods[i]; break; }
    }
    if (!mod) {
        setTimeout(tryHook, 100);
        return;
    }
    try {
        hookModule(mod);
    } catch (e) {
        log('hook error: ' + e);
        setTimeout(tryHook, 200);
    }
}

tryHook();

// 供测试：检查一段十六进制 ClientMessage 是否会被丢弃
rpc.exports = {
    check: function (hex) {
        var info = parseClientMessage(hexToBytes(hex));
        info.drop = shouldDrop(info);
        return info;
    },
    config: function () { return CONFIG; }
};
