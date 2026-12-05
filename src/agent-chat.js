const chat = document.getElementById("agent-chat");
if (chat) {
  const transcript = document.getElementById("agent-conversation");
  const status = document.getElementById("agent-reply-status");
  const input = chat.elements.question;
  const role = chat.elements.role;
  const button = chat.querySelector("button");
  let context = "";
  role.addEventListener("change", () => { context = ""; });

  chat.addEventListener("submit", async event => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question || button.disabled) return;
    const data = new FormData(chat);
    data.set("question", question);
    data.set("fragment", "true");
    data.set("context", context);
    button.disabled = true;
    role.disabled = true;
    input.readOnly = true;
    status.textContent = "Checking the current records and policy…";
    try {
      const reply = await fetch(chat.action, {method: "POST", body: data});
      if (reply.status === 409) throw new Error("The shipment changed. Reload this case and ask again.");
      if (reply.status === 429) throw new Error("The agents are busy. Try again shortly.");
      if (!reply.ok) throw new Error("The answer could not be loaded. Try again.");
      const result = new DOMParser().parseFromString(await reply.text(), "text/html");
      transcript.append(...result.body.children);
      while (transcript.children.length > 24) transcript.firstElementChild.remove();
      if (!/^(why|what evidence (supports that|should i check)|what should i do next)[?.! ]*$/i.test(question)) {
        context = question;
      }
      input.value = "";
      status.textContent = "Answer received. Ask a follow-up or choose another role.";
    } catch (error) {
      status.textContent = error.message;
    } finally {
      input.readOnly = false;
      role.disabled = false;
      button.disabled = false;
      input.focus();
    }
  });
}
