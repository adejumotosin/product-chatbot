const chatContainer = document.getElementById("chatContainer");
const productInput = document.getElementById("productInput");
const questionInput = document.getElementById("questionInput");
const sendBtn = document.getElementById("sendBtn");

sendBtn.onclick = askQuestion;
questionInput.onkeydown = (e) => { if(e.key === "Enter") askQuestion(); }

function appendMessage(sender, text, style="bg-gray-200 text-gray-800") {
    const msgDiv = document.createElement("div");
    msgDiv.className = `my-2 p-3 rounded-lg ${style}`;
    msgDiv.innerHTML = `<strong>${sender}:</strong> ${text.replace(/\n/g,'<br>')}`;
    chatContainer.appendChild(msgDiv);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

async function askQuestion() {
    const product = productInput.value.trim();
    const question = questionInput.value.trim();
    if (!product || !question) return;

    appendMessage("You", question, "bg-indigo-100 text-indigo-900");
    questionInput.value = "";
    appendMessage("AI", "Thinking...", "bg-gray-200 text-gray-800");

    const response = await fetch("/chat", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({product_name: product, question: question})
    });
    const data = await response.json();
    const answerWithSources = data.answer + "\n\nSources:\n" + data.sources.join("\n");
    // Update last "Thinking..." message
    chatContainer.lastChild.innerHTML = `<strong>AI:</strong> ${answerWithSources.replace(/\n/g,'<br>')}`;
}
