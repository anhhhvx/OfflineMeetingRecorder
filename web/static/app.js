const sessionListEl = document.getElementById("session-list");
const meetingTitleEl = document.getElementById("meeting-title");
const meetingMetaEl = document.getElementById("meeting-meta");
const audioPlayer = document.getElementById("audio-player");
const transcriptContainer = document.getElementById("transcript-container");
const searchInput = document.getElementById("search-input");
const searchCountEl = document.getElementById("search-count");
const recordingControls = document.querySelector(".recording-controls");
const recordStart = document.getElementById("record-start");
const recordStop = document.getElementById("record-stop");
const recordStatus = document.getElementById("record-status");

let currentTranscript = null;
let selectedSessionId = null;
let recording = null;
let recordingEnabled = false;
let recordingActionPending = false;
let recordingError = "";
let currentRecordingRequest = 0;
let sessionListRequest = 0;

const processingSteps = {
    finalizing: "Đang đóng bản ghi",
    validating: "Đang kiểm tra bản ghi",
    converting: "Đang chuyển sang WAV",
    transcribing: "Đang nhận dạng tiếng nói",
    diarizing: "Đang phân đoạn người nói",
    merging: "Đang ghép transcript",
};

function formatMs(ms) {
    const totalSec = Math.floor(ms / 1000);
    const mins = String(Math.floor(totalSec / 60)).padStart(2, "0");
    const secs = String(totalSec % 60).padStart(2, "0");
    return `${mins}:${secs}`;
}

// async function loadSessions() {
async function loadSessions(preferredSessionId = selectedSessionId) {
    const request = ++sessionListRequest;
    const res = await fetch("/api/sessions");
    const sessions = await res.json();
    if (request !== sessionListRequest) return;
    sessionListEl.innerHTML = "";

    const target = sessions.some(s => s.session_id === preferredSessionId)
        ? preferredSessionId : sessions[0]?.session_id;
    // sessions.forEach((s, index) => {
    sessions.forEach(s => {
        const li = document.createElement("li");
        li.className = "session-item";
        // li.innerHTML = `
        //   <div class="title">${s.title || s.session_id}</div>
        //   <div class="sub">${s.created_at || ""} ${s.duration_ms ? "• " + formatMs(s.duration_ms) : ""}</div>
        // `;
        const title = document.createElement("div");
        title.className = "title";
        title.textContent = s.title || s.session_id;
        const details = document.createElement("div");
        details.className = "sub";
        details.textContent = `${s.created_at || ""} ${s.duration_ms ? "• " + formatMs(s.duration_ms) : ""}`;
        li.append(title, details);
        li.onclick = () => {
            document.querySelectorAll(".session-item").forEach(el => el.classList.remove("active"));
            li.classList.add("active");
            selectSession(s);
        };
        sessionListEl.appendChild(li);

        // if (index === 0) li.click();
        if (s.session_id === target) li.click();
    });
}

async function selectSession(session) {
    selectedSessionId = session.session_id;
    currentTranscript = null;
    searchCountEl.textContent = "";
    transcriptContainer.textContent = "Đang tải transcript…";
    meetingTitleEl.textContent = session.title || session.session_id;
    meetingMetaEl.textContent = `ID: ${session.session_id} • Sample rate: ${session.sample_rate || 16000} Hz`;
    // audioPlayer.src = `/api/sessions/${session.session_id}/audio`;
    const sessionUrl = `/api/sessions/${encodeURIComponent(session.session_id)}`;
    audioPlayer.src = `${sessionUrl}/audio`;

    // const res = await fetch(`/api/sessions/${session.session_id}/transcript`);
    const res = await fetch(`${sessionUrl}/transcript`).catch(() => null);
    if (selectedSessionId !== session.session_id) return;
    if (!res) {
        transcriptContainer.textContent = "Không kết nối được với máy chủ.";
        return;
    }
    if (!res.ok) {
        transcriptContainer.innerHTML = `<p class="placeholder">Chưa có file transcript.json cho phiên này.</p>`;
        return;
    }
    // currentTranscript = await res.json();
    const transcript = await res.json();
    if (selectedSessionId !== session.session_id) return;
    currentTranscript = transcript;
    renderTranscript(searchInput.value.trim().toLowerCase());
}

function seekToMs(ms) {
    audioPlayer.currentTime = ms / 1000;
    audioPlayer.play();
}

function renderTranscript(keyword = "") {
    if (!currentTranscript) return;
    transcriptContainer.innerHTML = "";
    let matchCount = 0;

    const speakersMap = currentTranscript.speakers_map || {};

    currentTranscript.utterances.forEach((utt) => {
        // Nếu có từ khóa tìm kiếm, ẩn các đoạn không chứa từ khóa
        if (keyword && !utt.text.toLowerCase().includes(keyword)) {
            return;
        }

        const spkNum = parseInt(utt.speaker.replace(/\D/g, ""), 10) || 0;
        const div = document.createElement("div");
        div.className = `utterance spk-${spkNum % 3}`;

        const header = document.createElement("div");
        header.className = "utt-header";
        header.innerHTML = `
      <span class="speaker-badge">${speakersMap[utt.speaker] || utt.speaker}</span>
      <span class="timestamp-btn" title="Bấm để phát từ đoạn này">[${formatMs(utt.start_ms)} - ${formatMs(utt.end_ms)}]</span>
    `;
        header.querySelector(".timestamp-btn").onclick = () => seekToMs(utt.start_ms);

        const textDiv = document.createElement("div");
        textDiv.className = "utt-text";

        utt.words.forEach((w) => {
            const span = document.createElement("span");
            span.className = "word";
            span.textContent = w.text + " ";
            span.dataset.start = w.start_ms;
            span.dataset.end = w.end_ms;
            span.title = `Tua tới ${formatMs(w.start_ms)}`;

            if (keyword && w.text.toLowerCase().includes(keyword)) {
                span.classList.add("highlight");
                matchCount++;
            }

            span.onclick = () => seekToMs(w.start_ms);
            textDiv.appendChild(span);
        });

        div.appendChild(header);
        div.appendChild(textDiv);
        transcriptContainer.appendChild(div);
    });

    searchCountEl.textContent = keyword ? `Tìm thấy ${matchCount} từ khớp` : "";
}

// Tìm kiếm trực tiếp khi gõ
searchInput.addEventListener("input", (e) => {
    renderTranscript(e.target.value.trim().toLowerCase());
});

// Đồng bộ highlight từng từ khi audio đang chạy
audioPlayer.addEventListener("timeupdate", () => {
    const currentMs = audioPlayer.currentTime * 1000;
    document.querySelectorAll(".word").forEach((el) => {
        const start = Number(el.dataset.start);
        const end = Number(el.dataset.end);
        if (currentMs >= start && currentMs <= end) {
            el.classList.add("active-word");
        } else {
            el.classList.remove("active-word");
        }
    });
});

function renderRecording() {
    recordingControls.hidden = !recordingEnabled;
    const status = recording?.status;
    const busy = status === "recording" || status === "processing";
    recordStart.disabled = !recordingEnabled || recordingActionPending || busy;
    recordStop.disabled = !recordingEnabled || recordingActionPending || status !== "recording";
    const statusText = {
        recording: "Đang ghi âm",
        processing: processingSteps[recording?.stage] || "Đang xử lý",
        ready: "Transcript đã sẵn sàng",
        error: recording?.error || "Phiên xử lý thất bại",
    }[status];
    recordStatus.textContent = recordingError || statusText || "Sẵn sàng ghi âm";
}

async function showRecording(session) {
    const newlyReady = session?.status === "ready" &&
        (recording?.session_id !== session.session_id || recording?.status !== "ready");
    recording = session;
    renderRecording();
    if (newlyReady) await loadSessions(session.session_id);
}

async function refreshRecording() {
    if (recordingActionPending) return;
    const request = ++currentRecordingRequest;
    try {
        const response = await fetch("/api/recording", { cache: "no-store" });
        if (!response.ok) throw new Error("Không đọc được trạng thái ghi âm.");
        const { enabled, session } = await response.json();
        if (request !== currentRecordingRequest) return;
        recordingEnabled = enabled;
        await showRecording(session);
    } catch {
        if (request === currentRecordingRequest && !recordingError) {
            recordStatus.textContent = "Mất kết nối. Đang thử lại…";
        }
    }
}

async function changeRecording(url) {
    currentRecordingRequest++;
    recordingActionPending = true;
    recordingError = "";
    renderRecording();
    try {
        const response = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: "{}",
        });
        const metadata = await response.json();
        if (!response.ok) throw new Error(metadata.error || "Không thực hiện được yêu cầu ghi âm.");
        await showRecording(metadata);
    } catch (error) {
        recordingError = error.message;
    } finally {
        recordingActionPending = false;
        renderRecording();
        await refreshRecording();
    }
}

recordStart.addEventListener("click", () => changeRecording("/api/recording/start"));
recordStop.addEventListener("click", () => {
    if (recording?.status === "recording") {
        changeRecording(`/api/recording/${encodeURIComponent(recording.session_id)}/stop`);
    }
});

async function pollRecording() {
    await refreshRecording();
    setTimeout(pollRecording, 1500);
}

// loadSessions();
loadSessions().catch(() => {
    transcriptContainer.textContent = "Không tải được danh sách cuộc họp.";
});
pollRecording();
