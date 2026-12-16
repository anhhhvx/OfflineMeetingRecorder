const sessionListEl = document.getElementById("session-list");
const meetingTitleEl = document.getElementById("meeting-title");
const meetingMetaEl = document.getElementById("meeting-meta");
const audioPlayer = document.getElementById("audio-player");
const transcriptContainer = document.getElementById("transcript-container");
const searchInput = document.getElementById("search-input");
const searchCountEl = document.getElementById("search-count");

let currentTranscript = null;

function formatMs(ms) {
    const totalSec = Math.floor(ms / 1000);
    const mins = String(Math.floor(totalSec / 60)).padStart(2, "0");
    const secs = String(totalSec % 60).padStart(2, "0");
    return `${mins}:${secs}`;
}

async function loadSessions() {
    const res = await fetch("/api/sessions");
    const sessions = await res.json();
    sessionListEl.innerHTML = "";

    sessions.forEach((s, index) => {
        const li = document.createElement("li");
        li.className = "session-item";
        li.innerHTML = `
      <div class="title">${s.title || s.session_id}</div>
      <div class="sub">${s.created_at || ""} ${s.duration_ms ? "• " + formatMs(s.duration_ms) : ""}</div>
    `;
        li.onclick = () => {
            document.querySelectorAll(".session-item").forEach(el => el.classList.remove("active"));
            li.classList.add("active");
            selectSession(s);
        };
        sessionListEl.appendChild(li);

        if (index === 0) li.click();
    });
}

async function selectSession(session) {
    meetingTitleEl.textContent = session.title || session.session_id;
    meetingMetaEl.textContent = `ID: ${session.session_id} • Sample rate: ${session.sample_rate || 16000} Hz`;
    audioPlayer.src = `/api/sessions/${session.session_id}/audio`;

    const res = await fetch(`/api/sessions/${session.session_id}/transcript`);
    if (!res.ok) {
        transcriptContainer.innerHTML = `<p class="placeholder">Chưa có file transcript.json cho phiên này.</p>`;
        return;
    }
    currentTranscript = await res.json();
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

loadSessions();