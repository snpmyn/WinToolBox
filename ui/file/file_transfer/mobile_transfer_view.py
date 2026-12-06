MOBILE_HTML = r"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1.0, maximum-scale=1.0">

    <title>局域网文件传输</title>

    <style>
        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            padding: 20px 16px 40px;
            background: linear-gradient(180deg, #f3f6fc 0%, #f8fafc 100%);
            color: #1e293b;
            font-family: -apple-system, BlinkMacSystemFont,
                         "Segoe UI", "Microsoft YaHei", sans-serif;
        }

        .container {
            max-width: 600px;
            margin: 0 auto;
        }

        .header {
            margin-bottom: 14px;
        }

        .header h2 {
            margin: 0 0 5px;
            font-size: 22px;
            font-weight: 700;
            letter-spacing: -0.2px;
            color: #0f172a;
        }

        .header p {
            margin: 0;
            color: #64748b;
            font-size: 13px;
        }

        .card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 14px;
            padding: 18px;
            margin-bottom: 14px;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03);
        }

        .card-title {
            font-size: 15px;
            font-weight: 700;
            color: #0f172a;
            margin-bottom: 14px;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .upload-button {
            display: block;
            width: 100%;
            padding: 14px 16px;
            text-align: center;
            background: #2563eb;
            color: #ffffff;
            border-radius: 10px;
            font-size: 15px;
            font-weight: 600;
            cursor: pointer;
            -webkit-tap-highlight-color: transparent;
            user-select: none;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.2);
            transition: transform 0.1s ease, background-color 0.15s ease;
        }

        .upload-button:active {
            background: #1d4ed8;
            transform: scale(0.99);
        }

        .upload-button.disabled {
            background: #cbd5e1;
            color: #64748b;
            box-shadow: none;
            pointer-events: none;
            cursor: not-allowed;
        }

        input[type=file] {
            display: none;
        }

        .progress {
            width: 100%;
            height: 8px;
            margin-top: 14px;
            background: #e2e8f0;
            border-radius: 999px;
            overflow: hidden;
            display: none;
        }

        .progress-inner {
            height: 100%;
            width: 0;
            background: #2563eb;
            border-radius: 999px;
            transition: width .12s linear, background-color .15s ease;
        }

        .progress.uploading .progress-inner {
            background: #2563eb;
        }

        .progress.success .progress-inner {
            background: #16a34a;
        }

        .progress.error .progress-inner {
            background: #dc2626;
        }

        .progress.stopped .progress-inner {
            background: #94a3b8;
        }

        .upload-result {
            margin-top: 10px;
            padding: 10px 12px;
            border-radius: 10px;
            border: 1px solid #e2e8f0;
            background: #f8fafc;
            overflow: hidden;
            display: none;
        }

        .upload-result-top {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 13px;
            font-weight: 600;
            color: #334155;
            min-width: 0;
        }

        .upload-result-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            flex-shrink: 0;
            background: #94a3b8;
        }

        .upload-result-detail {
            margin-top: 4px;
            padding-left: 16px;
            padding-right: 4px;
            font-size: 12px;
            line-height: 1.5;
            color: #64748b;
            width: 100%;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            text-align: left;
            display: none;
        }

        .upload-result.uploading {
            background: #eff6ff;
            border-color: #bfdbfe;
        }

        .upload-result.uploading .upload-result-top {
            color: #1d4ed8;
        }

        .upload-result.uploading .upload-result-dot {
            background: #2563eb;
        }

        .upload-result.uploading .upload-result-detail {
            color: #3b82f6;
        }

        .upload-result.success {
            background: #f0fdf4;
            border-color: #bbf7d0;
        }

        .upload-result.success .upload-result-top {
            color: #15803d;
        }

        .upload-result.success .upload-result-dot {
            background: #16a34a;
        }

        .upload-result.disconnected,
        .upload-result.error {
            background: #fef2f2;
            border-color: #fecaca;
        }

        .upload-result.disconnected .upload-result-top,
        .upload-result.error .upload-result-top {
            color: #b91c1c;
        }

        .upload-result.disconnected .upload-result-dot,
        .upload-result.error .upload-result-dot {
            background: #dc2626;
        }

        .file-item {
            display: flex;
            flex-direction: column;
            padding: 14px 0;
            border-bottom: 1px solid #f1f5f9;
        }

        .file-item:first-child {
            padding-top: 2px;
        }

        .file-item:last-child {
            border-bottom: none;
            padding-bottom: 2px;
        }

        .file-head {
            display: flex;
            align-items: stretch;
            gap: 12px;
            min-height: 40px;
        }

        .file-icon {
            width: 40px;
            height: 40px;
            flex-shrink: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            background: #eff6ff;
            border: 1px solid #dbeafe;
            border-radius: 10px;
            font-size: 19px;
        }

        .file-meta {
            flex: 1;
            min-width: 0;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            min-height: 40px;
        }

        .file-name {
            font-size: 14px;
            font-weight: 600;
            line-height: 1.25;
            color: #0f172a;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        .file-size {
            color: #94a3b8;
            font-size: 12px;
            line-height: 1.2;
        }

        .file-body {
            margin-top: 8px;
        }

        .empty {
            padding: 28px 12px;
            color: #94a3b8;
            text-align: center;
            font-size: 13px;
            line-height: 1.6;
        }

        .empty-icon {
            font-size: 22px;
            line-height: 1.2;
            margin-bottom: 6px;
            opacity: 0.85;
        }

        .tip {
            color: #64748b;
            font-size: 12px;
            line-height: 1.5;
            margin-top: 12px;
            padding: 0 2px;
        }

        .connection-status {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            margin: 0 0 16px;
            padding: 7px 12px;
            border-radius: 999px;
            background: #f1f5f9;
            border: 1px solid #e2e8f0;
            color: #475569;
            font-size: 12px;
            font-weight: 500;
            line-height: 1.4;
            max-width: 100%;
        }

        .connection-status.connected {
            background: #f0fdf4;
            border-color: #bbf7d0;
            color: #15803d;
        }

        .connection-status.warning {
            background: #fffbeb;
            border-color: #fde68a;
            color: #b45309;
        }

        .connection-status.stopped {
            background: #fef2f2;
            border-color: #fecaca;
            color: #b91c1c;
        }

        .connection-dot {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #94a3b8;
            flex-shrink: 0;
        }

        .connection-dot.connected {
            background: #16a34a;
        }

        .connection-dot.warning {
            background: #d97706;
        }

        .connection-dot.stopped {
            background: #dc2626;
        }

        .received-status {
            color: #475569;
            font-size: 12px;
            line-height: 1.5;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        .receive-progress {
            width: 100%;
            height: 7px;
            margin-top: 7px;
            background: #e2e8f0;
            border-radius: 999px;
            overflow: hidden;
        }

        .receive-progress-inner {
            height: 100%;
            width: 0;
            background: #2563eb;
            border-radius: 999px;
            transition: width .12s linear;
        }

        .received-size {
            margin-top: 5px;
            color: #94a3b8;
            font-size: 12px;
        }

        .wechat-warning {
            display: none;
            padding: 13px 15px;
            margin-bottom: 14px;
            border: 1px solid #fed7aa;
            border-radius: 12px;
            background: #fff7ed;
            color: #9a3412;
            font-size: 13px;
            line-height: 1.65;
        }

        .wechat-warning-desc {
            margin-top: 4px;
            text-align: justify;
            text-justify: inter-ideograph;
            text-align-last: auto;
        }

        .copy-link-btn {
            margin-top: 9px;
            padding: 6px 12px;
            border: 1px solid #fdba74;
            border-radius: 7px;
            background: #ffffff;
            color: #c2410c;
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
            -webkit-tap-highlight-color: transparent;
        }

        .copy-link-btn:active {
            background: #ffedd5;
        }

        .copy-link-hint {
            margin-left: 8px;
            font-size: 12px;
            color: #c2410c;
        }

        .manual-link {
            display: none;
            margin-top: 8px;
            padding: 5px 10px;
            font-size: 12px;
            font-weight: 500;
            color: #1d4ed8;
            background: #eff6ff;
            border: 1px solid #bfdbfe;
            border-radius: 6px;
            cursor: pointer;
            -webkit-tap-highlight-color: transparent;
        }

        .manual-link:active {
            background: #dbeafe;
        }
    </style>
</head>

<body>

<div class="container">

    <div class="header">
        <h2>局域网文件传输</h2>
        <p>手机与电脑之间，轻松传输文件</p>
    </div>

    <div class="connection-status" id="connectionBadge">
        <span class="connection-dot" id="connectionDot"></span>
        <span id="connectionStatus">正在连接电脑...</span>
    </div>

    <div class="wechat-warning" id="wechatWarning">
        <strong>当前正在使用微信内置浏览器</strong><br>
        <div class="wechat-warning-desc">请点击右上角「…」选择「在浏览器打开」，或复制链接到系统浏览器接收文件：</div>
        <button type="button" class="copy-link-btn" id="copyPageUrlBtn">复制当前访问链接</button>
        <span class="copy-link-hint" id="copyUrlHint"></span>
    </div>

    <div class="card">

        <div class="card-title">手机发送到电脑</div>

        <label class="upload-button" id="uploadButton" for="fileInput">
            ＋ 选择手机文件
        </label>

        <input id="fileInput" type="file" multiple>

        <div class="progress" id="progress">
            <div class="progress-inner" id="progressInner"></div>
        </div>

        <div class="upload-result" id="uploadResult">
            <div class="upload-result-top">
                <span class="upload-result-dot"></span>
                <span id="uploadResultTitle"></span>
            </div>
            <div class="upload-result-detail" id="uploadResultDetail"></div>
        </div>

        <div class="tip">支持多选文件，上传后存入电脑接收目录。</div>

    </div>

    <div class="card">

        <div class="card-title">电脑发送到手机</div>

        <div id="receivedList">
            <div class="empty"><div class="empty-icon">📥</div><div>等待电脑发送文件</div></div>
        </div>

        <div class="tip">电脑点击「开始传输」后自动下载保存到手机</div>

    </div>

</div>

<script>
const TOKEN = __TOKEN__;

const fileInput = document.getElementById("fileInput");
const uploadButton = document.getElementById("uploadButton");
const progress = document.getElementById("progress");
const progressInner = document.getElementById("progressInner");
const uploadResult = document.getElementById("uploadResult");
const uploadResultTitle = document.getElementById("uploadResultTitle");
const uploadResultDetail = document.getElementById("uploadResultDetail");
const receivedList = document.getElementById("receivedList");

const connectionBadge = document.getElementById("connectionBadge");
const connectionDot = document.getElementById("connectionDot");
const connectionStatus = document.getElementById("connectionStatus");
const wechatWarning = document.getElementById("wechatWarning");
const copyPageUrlBtn = document.getElementById("copyPageUrlBtn");
const copyUrlHint = document.getElementById("copyUrlHint");

const IS_WECHAT = /MicroMessenger/i.test(navigator.userAgent);

let websocket = null;
let reconnectTimer = null;
let heartbeatTimer = null;
let reconnectDelay = 800;
let socketGeneration = 0;
let serverStopped = false;
let isUploading = false;
let lastUploadRawName = "";
let lastUploadOutcome = "";
let activeResultMode = "";
let activeResultTitle = "";
let resizeTimer = null;

const receiveTasks = new Map();
const IDB_NAME = "lan_transfer_chunks_v1";
const IDB_STORE = "chunks";
let idbPromise = null;

function setUploadProgressState(state = "uploading") {
    progress.classList.remove("uploading", "success", "error", "stopped");
    if (state) {
        progress.classList.add(state);
    }
}

function openChunkDB() {
    if (typeof indexedDB === "undefined") {
        return Promise.resolve(null);
    }
    if (idbPromise) {
        return idbPromise;
    }
    idbPromise = new Promise((resolve) => {
        try {
            const req = indexedDB.open(IDB_NAME, 1);
            req.onupgradeneeded = function() {
                const db = req.result;
                if (!db.objectStoreNames.contains(IDB_STORE)) {
                    db.createObjectStore(IDB_STORE, { keyPath: "key" });
                }
            };
            req.onsuccess = function() {
                resolve(req.result);
            };
            req.onerror = function() {
                resolve(null);
            };
        } catch (_) {
            resolve(null);
        }
    });
    return idbPromise;
}

function makeChunkKey(downloadId) {
    return String(TOKEN || "") + "::" + String(downloadId || "");
}

async function idbLoadTaskChunks(downloadId) {
    const db = await openChunkDB();
    if (!db || !downloadId) {
        return { chunks: [], receivedBytes: 0, size: 0, saved: false };
    }
    return new Promise((resolve) => {
        try {
            const tx = db.transaction(IDB_STORE, "readonly");
            const store = tx.objectStore(IDB_STORE);
            const req = store.get(makeChunkKey(downloadId));
            req.onsuccess = function() {
                const val = req.result;
                if (!val || !Array.isArray(val.chunks)) {
                    resolve({ chunks: [], receivedBytes: 0, size: 0, saved: false });
                    return;
                }
                const chunks = val.chunks.map((buf) => new Uint8Array(buf));
                const totalBytes = chunks.reduce((acc, c) => acc + c.byteLength, 0);
                resolve({
                    chunks: chunks,
                    receivedBytes: totalBytes,
                    size: Number(val.size || 0),
                    saved: Boolean(val.saved)
                });
            };
            req.onerror = function() {
                resolve({ chunks: [], receivedBytes: 0, size: 0, saved: false });
            };
        } catch (_) {
            resolve({ chunks: [], receivedBytes: 0, size: 0, saved: false });
        }
    });
}

async function idbSaveTaskChunks(task) {
    const db = await openChunkDB();
    if (!db || !task || !task.downloadId) {
        return;
    }
    const buffers = (task.chunks || []).map((c) => {
        if (c instanceof ArrayBuffer) return c;
        return c.buffer.slice(c.byteOffset, c.byteOffset + c.byteLength);
    });
    return new Promise((resolve) => {
        try {
            const tx = db.transaction(IDB_STORE, "readwrite");
            const store = tx.objectStore(IDB_STORE);
            store.put({
                key: makeChunkKey(task.downloadId),
                downloadId: task.downloadId,
                name: task.name || "",
                size: Number(task.size || 0),
                saved: Boolean(task.saved),
                chunks: buffers,
                updatedAt: Date.now()
            });
            tx.oncomplete = function() { resolve(true); };
            tx.onerror = function() { resolve(false); };
        } catch (_) {
            resolve(false);
        }
    });
}

async function idbDeleteTaskChunks(downloadId) {
    const db = await openChunkDB();
    if (!db || !downloadId) {
        return;
    }
    return new Promise((resolve) => {
        try {
            const tx = db.transaction(IDB_STORE, "readwrite");
            const store = tx.objectStore(IDB_STORE);
            store.delete(makeChunkKey(downloadId));
            tx.oncomplete = function() { resolve(true); };
            tx.onerror = function() { resolve(false); };
        } catch (_) {
            resolve(false);
        }
    });
}

async function idbClearAllChunks() {
    const db = await openChunkDB();
    if (!db) {
        return;
    }
    return new Promise((resolve) => {
        try {
            const tx = db.transaction(IDB_STORE, "readwrite");
            tx.objectStore(IDB_STORE).clear();
            tx.oncomplete = function() { resolve(true); };
            tx.onerror = function() { resolve(false); };
        } catch (_) {
            resolve(false);
        }
    });
}


function normalizeUploadFileName(file) {
    const rawName = String((file && file.name) || "").trim();
    const mime = String((file && file.type) || "").toLowerCase();
    const dotIdx = rawName.lastIndexOf(".");
    const base = dotIdx > 0 ? rawName.slice(0, dotIdx) : (rawName || ("img_" + Date.now()));
    const ext = dotIdx > 0 ? rawName.slice(dotIdx).toLowerCase() : "";

    const mimeToExt = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/pjpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif",
        "image/heic": ".heic",
        "image/heif": ".heif",
        "image/bmp": ".bmp"
    };

    const brokenImageExts = [".jp_", ".jpe", ".jpe_", ".jpeg_", ".pn_", ".png_", ".web_", ".webp_"];
    const validImageExts = [".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".heif", ".bmp"];

    if (brokenImageExts.includes(ext)) {
        return base + (mimeToExt[mime] || ".jpg");
    }

    if (!ext && mime.startsWith("image/")) {
        return base + (mimeToExt[mime] || ".jpg");
    }

    if (ext && mime.startsWith("image/") && !validImageExts.includes(ext)) {
        return base + (mimeToExt[mime] || ".jpg");
    }

    return rawName || ("file_" + Date.now());
}


function measureTextWidthPx(str, fontSizePx = 12) {
    const text = String(str || "");
    if (!text) return 0;
    let w = 0;
    for (const ch of text) {
        w += ch.charCodeAt(0) > 255 ? fontSizePx * 1.0 : fontSizePx * 0.56;
    }
    return w;
}

function getAvailWidthPx(el, fallbackOffset = 92) {
    if (el) {
        const rect = el.getBoundingClientRect();
        if (rect && rect.width > 20) {
            return Math.max(60, rect.width - 6);
        }
    }
    const containerWidth = uploadResult.clientWidth || Math.min(600, window.innerWidth || 390) - 32;
    return Math.max(80, containerWidth - fallbackOffset);
}

function truncateCharsToWidth(str, maxPx, fromEnd = false, fontSizePx = 12) {
    const chars = Array.from(String(str || ""));
    if (maxPx <= 0 || chars.length === 0) return "";
    let out = "";
    if (!fromEnd) {
        for (const ch of chars) {
            const next = out + ch;
            if (measureTextWidthPx(next, fontSizePx) > maxPx) break;
            out = next;
        }
        return out;
    }
    for (let i = chars.length - 1; i >= 0; i--) {
        const next = chars[i] + out;
        if (measureTextWidthPx(next, fontSizePx) > maxPx) break;
        out = next;
    }
    return out;
}

function formatMiddleEllipsis(text, availPx = 220, suffix = "", fontSizePx = 12) {
    const str = String(text || "");
    const suffixText = String(suffix || "");
    const suffixPx = measureTextWidthPx(suffixText, fontSizePx);
    const targetPx = Math.max(48, Number(availPx || 220) - suffixPx);

    if (measureTextWidthPx(str, fontSizePx) <= targetPx) {
        return str + suffixText;
    }

    const ellipsis = "…";
    const ellipsisPx = measureTextWidthPx(ellipsis, fontSizePx);
    const dotIdx = str.lastIndexOf(".");
    const hasExt = dotIdx > 0 && dotIdx < str.length - 1 && (str.length - dotIdx) <= 8;
    const ext = hasExt ? str.slice(dotIdx) : "";
    const base = hasExt ? str.slice(0, dotIdx) : str;
    const extPx = measureTextWidthPx(ext, fontSizePx);

    const innerPx = Math.max(24, targetPx - ellipsisPx - extPx);
    const headPx = Math.ceil(innerPx * 0.56);
    const tailPx = Math.max(12, innerPx - headPx);

    const head = truncateCharsToWidth(base, headPx, false, fontSizePx);
    const tail = truncateCharsToWidth(base, tailPx, true, fontSizePx);

    if (measureTextWidthPx(head + tail, fontSizePx) >= measureTextWidthPx(base, fontSizePx)) {
        return truncateCharsToWidth(str, Math.max(18, targetPx - ellipsisPx), false, fontSizePx) + ellipsis + suffixText;
    }
    return head + ellipsis + tail + ext + suffixText;
}

function formatOutcomeDetail(rawName, outcome, availPx) {
    if (!rawName) return "";
    const suffix = outcome ? (" " + outcome) : "";
    return formatMiddleEllipsis(rawName, availPx, suffix, 12);
}

function refreshAdaptiveLabels() {
    receiveTasks.forEach(function(task) {
        if (task && task.nameElement && task.name) {
            const avail = getAvailWidthPx(task.nameElement, 92);
            task.nameElement.textContent = formatMiddleEllipsis(task.name, avail, "", 14);
        }
    });

    if (uploadResult.style.display === "block" && lastUploadRawName && lastUploadOutcome) {
        if (activeResultTitle === "上传成功" || activeResultTitle === "上传失败" || activeResultTitle === "已断开") {
            const avail = getAvailWidthPx(uploadResultDetail, 36);
            renderUploadBanner(
                activeResultTitle,
                formatOutcomeDetail(lastUploadRawName, lastUploadOutcome, avail),
                activeResultMode || "normal"
            );
        }
    }
}

window.addEventListener("resize", function() {
    if (resizeTimer) {
        clearTimeout(resizeTimer);
    }
    resizeTimer = setTimeout(refreshAdaptiveLabels, 80);
});

if (typeof ResizeObserver !== "undefined") {
    const ro = new ResizeObserver(function() {
        refreshAdaptiveLabels();
    });
    ro.observe(uploadResult);
}


function syncUploadButtonState() {
    if (serverStopped || isUploading) {
        uploadButton.classList.add("disabled");
        uploadButton.setAttribute("aria-disabled", "true");
        fileInput.disabled = true;
    } else {
        uploadButton.classList.remove("disabled");
        uploadButton.removeAttribute("aria-disabled");
        fileInput.disabled = false;
    }
}


function renderUploadBanner(title, detail = "", mode = "normal") {
    activeResultTitle = title || "";
    activeResultMode = mode || "normal";
    uploadResult.className = "upload-result" + (mode ? " " + mode : "");
    uploadResultTitle.textContent = title;
    if (detail) {
        uploadResultDetail.textContent = detail;
        uploadResultDetail.style.display = "block";
    } else {
        uploadResultDetail.textContent = "";
        uploadResultDetail.style.display = "none";
    }
    uploadResult.style.display = title ? "block" : "none";
}


function setUploadStatusText(text, isStopped = false, isSuccess = false, rawName = "", isUploadingState = false) {
    if (!isStopped && isSuccess && text) {
        renderUploadBanner("上传成功", text, "success");
        return;
    }
    if (isStopped) {
        renderUploadBanner("已断开", text || "", "disconnected");
        return;
    }
    if (isUploadingState) {
        renderUploadBanner("正在传送", text || "", "uploading");
        return;
    }
    if (text) {
        renderUploadBanner("正在处理", text, "normal");
    } else {
        renderUploadBanner("", "", "normal");
    }
}


function applyStoppedUploadUI() {
    if (progress.style.display !== "none" && progress.style.display !== "") {
        setUploadProgressState("stopped");
    }
    if (lastUploadRawName && lastUploadOutcome) {
        const avail = getAvailWidthPx(uploadResultDetail, 36);
        renderUploadBanner(
            "已断开",
            formatOutcomeDetail(lastUploadRawName, lastUploadOutcome, avail),
            "disconnected"
        );
    } else if (uploadResult.style.display === "block" && uploadResultDetail.textContent) {
        renderUploadBanner("已断开", uploadResultDetail.textContent, "disconnected");
    } else {
        renderUploadBanner("已断开", "", "disconnected");
    }
}


function fallbackCopyText(text) {
    const input = document.createElement("textarea");
    input.value = text;
    input.style.position = "fixed";
    input.style.opacity = "0";
    document.body.appendChild(input);
    input.select();
    try {
        document.execCommand("copy");
        copyUrlHint.textContent = "已复制";
    } catch (e) {
        copyUrlHint.textContent = "请长按地址栏复制";
    }
    document.body.removeChild(input);
}


if (IS_WECHAT) {
    wechatWarning.style.display = "block";
    setConnectionStatus("请在系统浏览器中打开此页面接收文件", "warning");
    if (copyPageUrlBtn) {
        copyPageUrlBtn.addEventListener("click", function() {
            const fullUrl = location.href;
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(fullUrl).then(function() {
                    copyUrlHint.textContent = "已复制";
                }).catch(function() {
                    fallbackCopyText(fullUrl);
                });
            } else {
                fallbackCopyText(fullUrl);
            }
        });
    }
}


function formatSize(size) {
    size = Number(size) || 0;
    const units = ["B", "KB", "MB", "GB", "TB"];

    for (const unit of units) {
        if (size < 1024) {
            return size.toFixed(1) + " " + unit;
        }
        size /= 1024;
    }

    return size.toFixed(1) + " TB";
}


function setConnectionStatus(text, state) {
    connectionStatus.textContent = text;
    connectionDot.classList.remove("connected", "warning", "stopped");
    connectionBadge.classList.remove("connected", "warning", "stopped");

    if (state === "connected") {
        connectionDot.classList.add("connected");
        connectionBadge.classList.add("connected");
    } else if (state === "warning") {
        connectionDot.classList.add("warning");
        connectionBadge.classList.add("warning");
    } else if (state === "stopped") {
        connectionDot.classList.add("stopped");
        connectionBadge.classList.add("stopped");
    }
    syncUploadButtonState();
}


function clearReconnectTimer() {
    if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
    }
}


function stopHeartbeat() {
    if (heartbeatTimer) {
        clearInterval(heartbeatTimer);
        heartbeatTimer = null;
    }
}


function startHeartbeat(ws, generation) {
    stopHeartbeat();
    heartbeatTimer = setInterval(function() {
        if (
            websocket !== ws ||
            generation !== socketGeneration ||
            ws.readyState !== WebSocket.OPEN
        ) {
            return;
        }
        try {
            ws.send(JSON.stringify({ type: "ping" }));
        } catch (e) {
            try {
                ws.close();
            } catch (_) {}
        }
    }, 15000);
}


function scheduleReconnect(immediate = false) {
    if (IS_WECHAT || serverStopped || document.hidden) {
        return;
    }

    if (reconnectTimer && !immediate) {
        return;
    }

    if (immediate && reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
    }

    const delay = immediate ? 120 : reconnectDelay;
    reconnectTimer = setTimeout(function() {
        reconnectTimer = null;
        connectReceiver();
    }, delay);

    if (!immediate) {
        reconnectDelay = Math.min(8000, Math.floor(reconnectDelay * 1.6));
    }
}


function connectReceiver() {
    if (IS_WECHAT || serverStopped) {
        return;
    }

    clearReconnectTimer();

    if (
        websocket &&
        (
            websocket.readyState === WebSocket.CONNECTING ||
            websocket.readyState === WebSocket.OPEN
        )
    ) {
        return;
    }

    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const url =
        protocol + "//" + location.host +
        "/ws?token=" + encodeURIComponent(TOKEN);

    const ws = new WebSocket(url);
    const generation = ++socketGeneration;
    websocket = ws;

    setConnectionStatus("正在连接电脑...", "connecting");

    ws.onopen = function() {
        if (websocket !== ws || generation !== socketGeneration) {
            return;
        }
        reconnectDelay = 800;
        startHeartbeat(ws, generation);
        setConnectionStatus("已连接电脑 · 等待接收文件", "connected");
        receiveTasks.forEach(function(task) {
            if (task && task.status === "success" && task.saved) {
                notifyFileSaved(task);
            }
        });
    };

    ws.onmessage = function(event) {
        if (websocket !== ws || generation !== socketGeneration) {
            return;
        }
        if (typeof event.data !== "string") {
            return;
        }

        let message;
        try {
            message = JSON.parse(event.data);
        } catch (e) {
            return;
        }

        handleServerMessage(message);
    };

    ws.onerror = function() {
        if (websocket !== ws || generation !== socketGeneration || serverStopped) {
            return;
        }
        setConnectionStatus("连接波动 · 准备重连", "warning");
    };

    ws.onclose = function() {
        stopHeartbeat();
        if (websocket !== ws || generation !== socketGeneration) {
            return;
        }
        websocket = null;

        if (serverStopped) {
            return;
        }

        setConnectionStatus("连接已断开，正在重连...", "warning");
        scheduleReconnect(false);
    };
}


function isTaskBytesComplete(task) {
    if (!task) return false;
    if (task.size > 0 && task.receivedBytes >= task.size) {
        return true;
    }
    if (task.size === 0 && task.receivedBytes > 0) {
        return true;
    }
    return false;
}


function notifyFileSaved(task) {
    if (!task || task.notifiedSaved) {
        return;
    }
    if (!websocket || websocket.readyState !== WebSocket.OPEN) {
        return;
    }
    try {
        websocket.send(JSON.stringify({
            type: "file_saved",
            id: task.id || "",
            download_id: task.downloadId || ""
        }));
        task.notifiedSaved = true;
    } catch (_) {}
}


function saveBlobToDevice(task) {
    if (!task.chunks || task.chunks.length === 0) {
        return;
    }
    const alreadySaved = Boolean(task.saved);
    task.saved = true;
    idbSaveTaskChunks(task);

    if (!alreadySaved) {
        const blob = new Blob(task.chunks, { type: "application/octet-stream" });
        const objectUrl = URL.createObjectURL(blob);

        const link = document.createElement("a");
        link.href = objectUrl;
        link.download = task.name || "received_file";
        link.style.display = "none";

        document.body.appendChild(link);
        link.click();

        setTimeout(function() {
            link.remove();
            URL.revokeObjectURL(objectUrl);
            idbDeleteTaskChunks(task.downloadId);
        }, 12000);
    }

    notifyFileSaved(task);
}


function markDownloadSuccess(task) {
    const finalTotal = task.size > 0 ? task.size : task.receivedBytes;
    updateReceiveProgress(task, finalTotal, finalTotal);
    updateReceiveStatus(task, "success", "下载完成");
    saveBlobToDevice(task);
}


function abortExistingStream(task, markManualRetry = false) {
    if (!task) return;
    if (markManualRetry) {
        task.streamEpoch = (task.streamEpoch || 0) + 1;
    }
    if (task.abortController) {
        try {
            task.abortController.abort();
        } catch (_) {}
        task.abortController = null;
    }
    if (markManualRetry) {
        task.downloading = false;
    }
}


function buildDownloadUrlWithEpoch(baseUrl, epoch) {
    if (!baseUrl) return "";
    const sep = baseUrl.indexOf("?") >= 0 ? "&" : "?";
    return baseUrl + sep + "stream_epoch=" + encodeURIComponent(String(epoch || 0));
}


async function streamDownloadTask(task, forceRestart = false) {
    if (!task.downloadUrl || serverStopped || IS_WECHAT) {
        return;
    }
    if (task.status === "success") {
        return;
    }
    if (task.downloading && !forceRestart) {
        return;
    }
    if (forceRestart) {
        abortExistingStream(task, true);
    }

    const epoch = (task.streamEpoch || 0) + 1;
    task.streamEpoch = epoch;
    task.downloading = true;
    task.pausedForBackground = false;

    const isCurrentEpoch = function() {
        return !serverStopped && task.streamEpoch === epoch && task.status !== "success";
    };

    updateReceiveStatus(task, "sending", task.receivedBytes > 0 ? "正在续传..." : "正在下载");

    let transientRetries = 0;
    const maxTransientRetries = 3;

    try {
        while (isCurrentEpoch()) {
            if (document.hidden) {
                task.pausedForBackground = true;
                updateReceiveStatus(task, "interrupted", "切到后台暂停，切回后自动续传");
                break;
            }

            const controller = new AbortController();
            task.abortController = controller;

            const headers = {};
            const startByte = task.receivedBytes || 0;
            if (startByte > 0 && task.size > 0 && startByte < task.size) {
                headers["Range"] = "bytes=" + startByte + "-" + (task.size - 1);
            }

            const reqUrl = buildDownloadUrlWithEpoch(task.downloadUrl, epoch);
            const resp = await fetch(reqUrl, {
                method: "GET",
                headers: headers,
                cache: "no-store",
                signal: controller.signal
            });

            if (!isCurrentEpoch()) {
                break;
            }

            if (resp.status === 410) {
                if (isTaskBytesComplete(task)) {
                    markDownloadSuccess(task);
                } else {
                    updateReceiveStatus(task, "failed", "任务已完成，请重新从电脑发起");
                }
                break;
            }

            if (resp.status === 409) {
                transientRetries += 1;
                if (transientRetries <= maxTransientRetries) {
                    updateReceiveStatus(task, "sending", "正在释放旧连接，准备续传...");
                    await new Promise(r => setTimeout(r, 350 * transientRetries));
                    continue;
                }
                throw new Error("HTTP 409");
            }

            if (!resp.ok && resp.status !== 206) {
                throw new Error("HTTP " + resp.status);
            }

            transientRetries = 0;

            if (resp.status === 200 && startByte > 0) {
                task.chunks = [];
                task.receivedBytes = 0;
                task.current = 0;
            }

            const contentLength = Number(resp.headers.get("Content-Length") || 0);
            if (!task.size && contentLength > 0) {
                task.size = startByte + contentLength;
            }

            let lastPersistAt = performance.now();
            if (!resp.body || !resp.body.getReader) {
                const buf = await resp.arrayBuffer();
                if (!isCurrentEpoch()) {
                    break;
                }
                const bytes = new Uint8Array(buf);
                if (bytes.byteLength > 0) {
                    task.chunks.push(bytes);
                    task.receivedBytes += bytes.byteLength;
                    updateReceiveProgress(task, task.receivedBytes, task.size || task.receivedBytes);
                    await idbSaveTaskChunks(task);
                }
            } else {
                const reader = resp.body.getReader();
                try {
                    while (true) {
                        if (serverStopped) {
                            throw new Error("电脑端已停止服务");
                        }
                        if (!isCurrentEpoch()) {
                            try { await reader.cancel(); } catch (_) {}
                            break;
                        }
                        if (document.hidden) {
                            task.pausedForBackground = true;
                            try { await reader.cancel(); } catch (_) {}
                            await idbSaveTaskChunks(task);
                            updateReceiveStatus(task, "interrupted", "切到后台暂停，切回后自动续传");
                            break;
                        }
                        const { done, value } = await reader.read();
                        if (done) {
                            await idbSaveTaskChunks(task);
                            break;
                        }
                        if (!isCurrentEpoch()) {
                            try { await reader.cancel(); } catch (_) {}
                            break;
                        }
                        if (value && value.byteLength > 0) {
                            const copy = new Uint8Array(value);
                            task.chunks.push(copy);
                            task.receivedBytes += copy.byteLength;
                            updateReceiveProgress(task, task.receivedBytes, task.size || task.receivedBytes);
                            const nowMs = performance.now();
                            if (nowMs - lastPersistAt >= 350) {
                                lastPersistAt = nowMs;
                                idbSaveTaskChunks(task);
                            }
                        }
                    }
                } finally {
                    try { reader.releaseLock(); } catch (_) {}
                }
            }

            if (!isCurrentEpoch() || document.hidden) {
                break;
            }

            if (isTaskBytesComplete(task)) {
                markDownloadSuccess(task);
                break;
            }

            await new Promise(r => setTimeout(r, 250));
        }
    } catch (err) {
        if (task.chunks && task.chunks.length > 0 && task.status !== "success") {
            idbSaveTaskChunks(task);
        }

        if (task.streamEpoch !== epoch) {
            return;
        }

        if (!document.hidden && !serverStopped && isTaskBytesComplete(task)) {
            markDownloadSuccess(task);
        } else if (serverStopped) {
            updateReceiveStatus(task, "failed", "电脑端已停止服务");
        } else if (document.hidden) {
            task.pausedForBackground = true;
            updateReceiveStatus(task, "interrupted", "切屏导致连接中断，切回后自动续传");
        } else {
            updateReceiveStatus(task, "interrupted", "连接已断开，可点击继续下载");
        }
    } finally {
        if (task.streamEpoch === epoch) {
            task.downloading = false;
            task.abortController = null;
        }
    }
}


document.addEventListener("visibilitychange", function() {
    if (document.hidden) {
        receiveTasks.forEach(function(task) {
            if (task.status !== "success") {
                task.pausedForBackground = true;
                abortExistingStream(task, true);
            }
        });
        return;
    }

    if (!serverStopped && !IS_WECHAT) {
        if (
            !websocket ||
            (
                websocket.readyState !== WebSocket.OPEN &&
                websocket.readyState !== WebSocket.CONNECTING
            )
        ) {
            scheduleReconnect(true);
        }

        receiveTasks.forEach(function(task) {
            if (task.status === "success" && task.saved) {
                notifyFileSaved(task);
                return;
            }
            if (
                task.status !== "success" &&
                task.status !== "failed" &&
                task.downloadUrl
            ) {
                task.pausedForBackground = false;
                streamDownloadTask(task, true);
            }
        });
    }
});

window.addEventListener("online", function() {
    if (!serverStopped && !IS_WECHAT) {
        reconnectDelay = 800;
        scheduleReconnect(true);
        receiveTasks.forEach(function(task) {
            if (
                !document.hidden &&
                task.status !== "success" &&
                task.status !== "failed" &&
                task.downloadUrl
            ) {
                streamDownloadTask(task, true);
            }
        });
    }
});

window.addEventListener("pagehide", function() {
    receiveTasks.forEach(function(task) {
        abortExistingStream(task, true);
        if (task.chunks && task.chunks.length > 0 && task.status !== "success") {
            idbSaveTaskChunks(task);
        }
    });
});


function createReceiveTask(message) {
    const downloadId = message.download_id;
    if (!downloadId) {
        return null;
    }

    if (receiveTasks.has(downloadId)) {
        return receiveTasks.get(downloadId);
    }

    if (
        receivedList.children.length === 1 &&
        receivedList.querySelector(".empty")
    ) {
        receivedList.innerHTML = "";
    }

    const item = document.createElement("div");
    item.className = "file-item";
    item.id = "receiving-" + downloadId;

    const head = document.createElement("div");
    head.className = "file-head";

    const icon = document.createElement("div");
    icon.className = "file-icon";
    icon.textContent = "📄";

    const meta = document.createElement("div");
    meta.className = "file-meta";

    const rawName = message.name || "未知文件";
    const name = document.createElement("div");
    name.className = "file-name";
    name.title = rawName;
    name.textContent = rawName;

    const size = document.createElement("div");
    size.className = "file-size";
    size.textContent = formatSize(message.size || message.total || 0);

    meta.appendChild(name);
    meta.appendChild(size);

    head.appendChild(icon);
    head.appendChild(meta);

    const body = document.createElement("div");
    body.className = "file-body";

    const status = document.createElement("div");
    status.className = "received-status";
    status.textContent = "等待下载";

    const receiveProgress = document.createElement("div");
    receiveProgress.className = "receive-progress";

    const inner = document.createElement("div");
    inner.className = "receive-progress-inner";
    receiveProgress.appendChild(inner);

    const receivedSize = document.createElement("div");
    receivedSize.className = "received-size";
    const total = Number(message.size || message.total || 0);
    receivedSize.textContent = formatSize(0) + " / " + formatSize(total);

    const manualBtn = document.createElement("button");
    manualBtn.type = "button";
    manualBtn.className = "manual-link";
    manualBtn.textContent = "继续 / 重新下载该文件";

    body.appendChild(status);
    body.appendChild(receiveProgress);
    body.appendChild(receivedSize);
    body.appendChild(manualBtn);

    item.appendChild(head);
    item.appendChild(body);
    receivedList.appendChild(item);

    const task = {
        id: message.id,
        downloadId: downloadId,
        name: rawName,
        size: total,
        current: 0,
        receivedBytes: 0,
        chunks: [],
        saved: false,
        notifiedSaved: false,
        downloading: false,
        streamEpoch: 0,
        pausedForBackground: false,
        abortController: null,
        status: "waiting",
        downloadUrl: message.download_url || "",
        item: item,
        nameElement: name,
        statusElement: status,
        progressElement: inner,
        sizeElement: receivedSize,
        manualLinkElement: manualBtn
    };

    name.textContent = formatMiddleEllipsis(rawName, getAvailWidthPx(name, 92), "", 14);

    manualBtn.addEventListener("click", function() {
        if (!serverStopped && !IS_WECHAT && task.downloadUrl && task.status !== "success") {
            task.pausedForBackground = false;
            streamDownloadTask(task, true);
        }
    });

    task.restoredPromise = idbLoadTaskChunks(downloadId).then(function(restored) {
        if (!restored || restored.receivedBytes <= 0) {
            return task;
        }
        if (task.receivedBytes === 0 && (!task.chunks || task.chunks.length === 0)) {
            task.chunks = restored.chunks;
            task.receivedBytes = restored.receivedBytes;
            task.current = Math.max(task.current || 0, restored.receivedBytes);
            const total = task.size || restored.size || restored.receivedBytes;
            if (total > 0) {
                task.size = total;
            }
            updateReceiveProgress(task, task.receivedBytes, task.size);
            if (restored.saved && isTaskBytesComplete(task)) {
                task.saved = true;
                updateReceiveStatus(task, "success", "下载完成");
                notifyFileSaved(task);
            } else {
                updateReceiveStatus(task, "sending", "已恢复进度，正在续传...");
            }
        }
        return task;
    });

    receiveTasks.set(downloadId, task);
    return task;
}


function updateReceiveProgress(task, current, total) {
    current = Math.max(0, Number(current) || 0);
    total = Math.max(0, Number(total) || task.size || 0);
    if (total > 0) {
        current = Math.min(current, total);
    }

    task.current = Math.max(task.current || 0, current);
    task.size = total;

    const percent = total > 0 ? Math.min(100, task.current * 100 / total) : 0;
    task.progressElement.style.width = percent + "%";
    task.sizeElement.textContent = formatSize(task.current) + " / " + formatSize(total);
}


function updateReceiveStatus(task, status, message) {
    task.status = status;

    const labels = {
        waiting: "等待下载",
        sending: "正在下载",
        interrupted: "连接已断开",
        success: "下载完成",
        failed: "下载失败"
    };

    let text = labels[status] || status;
    if (message) {
        text += "：" + message;
    }

    task.statusElement.textContent = text;

    const canRetry = !serverStopped && !IS_WECHAT && Boolean(task.downloadUrl) && status !== "success";

    if (status === "success") {
        task.statusElement.style.color = "#15803d";
        task.progressElement.style.background = "#16a34a";
        task.manualLinkElement.style.display = "none";
    } else if (status === "failed") {
        task.statusElement.style.color = "#b91c1c";
        task.progressElement.style.background = "#dc2626";
        task.manualLinkElement.style.display = canRetry ? "inline-block" : "none";
    } else if (status === "interrupted") {
        task.statusElement.style.color = "#b45309";
        task.progressElement.style.background = "#d97706";
        task.manualLinkElement.style.display = canRetry ? "inline-block" : "none";
    } else {
        task.statusElement.style.color = "#475569";
        task.progressElement.style.background = "#2563eb";
        task.manualLinkElement.style.display = "none";
    }
}


async function startAutomaticDownload(message) {
    if (IS_WECHAT) {
        return;
    }

    const task = createReceiveTask(message);
    if (!task) {
        return;
    }

    if (task.restoredPromise) {
        await task.restoredPromise;
    }

    task.downloadUrl = message.download_url || task.downloadUrl;
    if (task.status === "success") {
        notifyFileSaved(task);
        return;
    }
    if (task.downloading) {
        return;
    }

    if (!task.receivedBytes) {
        updateReceiveStatus(task, "waiting");
    }
    streamDownloadTask(task, false);
}


async function handleTaskSnapshot(message) {
    const task = createReceiveTask(message);
    if (!task) {
        return;
    }

    if (task.restoredPromise) {
        await task.restoredPromise;
    }

    task.downloadUrl = message.download_url || task.downloadUrl;
    const total = Number(message.total || message.size || task.size || 0);
    if (total > 0) {
        task.size = total;
    }

    if (message.status === "success") {
        if (task.receivedBytes > 0 && task.chunks && task.chunks.length > 0) {
            updateReceiveProgress(task, task.receivedBytes, task.size || task.receivedBytes);
            saveBlobToDevice(task);
        } else {
            updateReceiveProgress(task, total, total);
        }
        updateReceiveStatus(task, "success", "下载完成");
        return;
    }

    if (message.status === "failed") {
        updateReceiveStatus(task, "failed", message.message || "传输失败");
        idbDeleteTaskChunks(task.downloadId);
        return;
    }

    if (task.receivedBytes > 0) {
        updateReceiveProgress(task, task.receivedBytes, task.size);
    }

    if (isTaskBytesComplete(task)) {
        markDownloadSuccess(task);
        return;
    }

    if (task.status !== "success" && !task.downloading && task.downloadUrl) {
        streamDownloadTask(task, false);
    }
}


function handleServerMessage(message) {
    if (message.type === "pong") {
        return;
    }

    if (message.type === "server_stopped") {
        serverStopped = true;
        idbClearAllChunks();
        clearReconnectTimer();
        stopHeartbeat();

        receiveTasks.forEach(function(task) {
            abortExistingStream(task, true);
            if (task.status !== "success") {
                updateReceiveStatus(task, "failed", "电脑端已停止服务");
            } else if (task.manualLinkElement) {
                task.manualLinkElement.style.display = "none";
            }
        });

        setConnectionStatus(
            "电脑端已断开，请刷新页面或重新连接",
            "stopped"
        );
        applyStoppedUploadUI();
        return;
    }

    if (message.type === "transfer_start") {
        setConnectionStatus("电脑已开始传输 · 准备接收文件", "connected");
        return;
    }

    if (message.type === "file_start") {
        startAutomaticDownload(message);
        return;
    }

    if (message.type === "task_snapshot") {
        handleTaskSnapshot(message);
        return;
    }

    if (message.type === "download_started") {
        const task = receiveTasks.get(message.download_id);
        if (task && task.status !== "success") {
            updateReceiveStatus(task, "sending");
        }
        setConnectionStatus("正在接收文件...", "connected");
        return;
    }

    if (message.type === "file_progress") {
        setConnectionStatus("正在接收文件...", "connected");
        return;
    }

    if (message.type === "file_end") {
        const task = receiveTasks.get(message.download_id);
        if (task && task.status !== "success" && isTaskBytesComplete(task)) {
            markDownloadSuccess(task);
        }
        return;
    }

    if (message.type === "file_error") {
        const task = receiveTasks.get(message.download_id);
        if (task && task.status !== "success") {
            const msgEpoch = Number(message.stream_epoch || 0);
            if (msgEpoch > 0 && task.streamEpoch > 0 && msgEpoch < task.streamEpoch) {
                return;
            }
            if (isTaskBytesComplete(task)) {
                markDownloadSuccess(task);
            } else if (!task.downloading) {
                updateReceiveStatus(task, "interrupted", message.message || "连接已断开，切回后自动续传");
            }
        }
        return;
    }

    if (message.type === "transfer_end") {
        setConnectionStatus(
            "传输完成：成功 " + message.success +
            " 个，失败 " + message.failed + " 个",
            message.failed > 0 ? "warning" : "connected"
        );
        return;
    }
}


fileInput.addEventListener("change", async function() {
    if (serverStopped) {
        setUploadProgressState("stopped");
        applyStoppedUploadUI();
        fileInput.value = "";
        return;
    }

    const files = Array.from(fileInput.files);
    if (files.length === 0) {
        return;
    }

    isUploading = true;
    syncUploadButtonState();

    let okCount = 0;
    let failCount = 0;

    for (let i = 0; i < files.length; i++) {
        if (serverStopped) {
            break;
        }

        const file = files[i];
        const uploadName = normalizeUploadFileName(file);
        setUploadProgressState("uploading");
        progress.style.display = "block";
        progressInner.style.width = "0%";
        const avail = getAvailWidthPx(uploadResultDetail, 36);
        const nameForProgress = formatMiddleEllipsis(uploadName, avail, "", 12);
        setUploadStatusText(
            nameForProgress + " (" + (i + 1) + "/" + files.length + ")",
            false,
            false,
            "",
            true
        );

        try {
            await uploadFile(file, uploadName);
            okCount++;
        } catch (error) {
            failCount++;
            lastUploadRawName = uploadName;
            lastUploadOutcome = "已失败";
            if (!serverStopped) {
                setUploadProgressState("error");
            }
            const curAvail = getAvailWidthPx(uploadResultDetail, 36);
            renderUploadBanner(
                serverStopped ? "已断开" : "上传失败",
                formatOutcomeDetail(lastUploadRawName, lastUploadOutcome, curAvail),
                "disconnected"
            );
        }
    }

    isUploading = false;
    syncUploadButtonState();

    if (serverStopped) {
        applyStoppedUploadUI();
    } else if (files.length > 1) {
        const summary = "成功 " + okCount + " 个，失败 " + failCount + " 个";
        if (failCount === 0) {
            setUploadProgressState("success");
            progressInner.style.width = "100%";
            renderUploadBanner("上传成功", summary, "success");
        } else {
            setUploadProgressState("error");
            renderUploadBanner("部分失败", summary, "disconnected");
        }
    }

    fileInput.value = "";
});


function uploadFile(file, uploadName) {
    return new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        const url =
            "/upload?token=" + encodeURIComponent(TOKEN) +
            "&filename=" + encodeURIComponent(uploadName);

        xhr.open("POST", url, true);

        xhr.upload.onprogress = function(event) {
            if (event.lengthComputable) {
                const percent = Math.floor(event.loaded * 100 / event.total);
                setUploadProgressState("uploading");
                progressInner.style.width = percent + "%";
                setUploadStatusText(
                    percent + "% · " + formatSize(event.loaded) + " / " + formatSize(event.total),
                    false,
                    false,
                    "",
                    true
                );
            }
        };

        xhr.onload = function() {
            let result = {};
            try {
                result = JSON.parse(xhr.responseText);
            } catch (e) {
                reject(new Error("服务器响应异常"));
                return;
            }

            if (xhr.status >= 200 && xhr.status < 300 && result.success) {
                setUploadProgressState("success");
                progressInner.style.width = "100%";
                lastUploadRawName = uploadName;
                lastUploadOutcome = "已成功";
                const avail = getAvailWidthPx(uploadResultDetail, 36);
                renderUploadBanner(
                    "上传成功",
                    formatOutcomeDetail(lastUploadRawName, lastUploadOutcome, avail),
                    "success"
                );
                resolve();
            } else {
                reject(new Error(result.message || "上传失败"));
            }
        };

        xhr.onerror = function() {
            reject(new Error("网络连接失败"));
        };

        xhr.onabort = function() {
            reject(new Error("上传已取消"));
        };

        xhr.send(file);
    });
}


if (!IS_WECHAT) {
    connectReceiver();
}
</script>

</body>
</html>
"""
