let isQuizMode = false;
let currentCorrectConcept = "";

async function uploadFile() {
    const fileInput = document.getElementById('fileInput');
    if (!fileInput.files[0]) return alert("Please select a PDF file first!");

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);

    const response = await fetch('/api/upload', { method: 'POST', body: formData });
    const data = await response.json();
    
    if (data.status === "Success") {
        const tagContainer = document.getElementById('keyword-tags');
        tagContainer.innerHTML = "<strong>Detected Concepts:</strong><br>" + 
            data.keywords.map(k => `<span class="tag">${k.toUpperCase()}</span>`).join('');
        
        const win = document.getElementById('chat-window');
        win.innerHTML += `<div class="tutor-msg">Document processed successfully. ${data.keywords.length} key concepts identified.</div>`;
    }
}

async function getSummary() {
    const response = await fetch('/api/summarize');
    const data = await response.json();
    document.getElementById('summary-text').innerText = data.summary;
    document.getElementById('summary-display').style.display = 'block';
}

async function sendQuery() {
    const input = document.getElementById('userInput');
    const win = document.getElementById('chat-window');
    const msg = input.value.trim();
    if (!msg) return;

    win.innerHTML += `<div class="user-msg"><b>You:</b> ${msg}</div>`;
    input.value = "";

    const endpoint = isQuizMode ? '/api/evaluate' : '/api/chat';
    const payload = isQuizMode ? 
        { answer: msg, correct_concept: currentCorrectConcept } : 
        { message: msg };

    const response = await fetch(endpoint, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(payload)
    });
    
    const result = await response.json();
    win.innerHTML += `<div class="tutor-msg"><b>Tutor:</b> ${isQuizMode ? result.feedback : result.response}</div>`;
    
    // Auto-scroll to bottom
    win.scrollTop = win.scrollHeight;

    if (isQuizMode) {
        setTimeout(startQuiz, 3500); // Wait a bit before next question
    }
}

async function startQuiz() {
    isQuizMode = true;
    const win = document.getElementById('chat-window');
    win.innerHTML += `<div class="tutor-msg"><i>Engaging difficulty engine... Generating question.</i></div>`;
    win.scrollTop = win.scrollHeight;
    
    const response = await fetch('/api/question');
    const data = await response.json();
    currentCorrectConcept = data.correct_concept;
    win.innerHTML += `<div class="tutor-msg"><b>Tutor (Quiz):</b> ${data.question}</div>`;
    win.scrollTop = win.scrollHeight;
}

async function showFlashcards() {
    const response = await fetch('/api/flashcards');
    const cards = await response.json();
    const flashcardDiv = document.getElementById('flashcards');
    
    flashcardDiv.innerHTML = ""; 

    if (cards.length === 0) {
        flashcardDiv.innerHTML = "<p style='color: var(--text-muted);'>No concepts detected yet.</p>";
        return;
    }

    cards.forEach(card => {
        const cardEl = document.createElement('div');
        cardEl.className = 'card';
        cardEl.onclick = function() { this.classList.toggle('flipped'); };
        cardEl.innerHTML = `
            <div class="card-inner">
                <div class="card-front"><b>${card.front}</b></div>
                <div class="card-back">${card.back}</div>
            </div>
        `;
        flashcardDiv.appendChild(cardEl);
    });
}