const form = document.getElementById("agent-run");
form?.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (form.dataset.busy) return;
  const target = event.submitter?.formAction || form.action;
  const message = document.getElementById("run-message");
  form.dataset.busy = "1";
  const buttons = Array.from(form.querySelectorAll("button"));
  buttons.forEach(button => { button.disabled = true; });
  message.textContent = "Request sent for Billing agent and Freight agent…";
  let active = true;
  let timer;
  const controller = new AbortController();
  async function refresh() {
    try {
      const response = await fetch(form.dataset.status, {cache: "no-store", signal: controller.signal});
      if (response.ok) {
        const data = await response.json();
        if (active && data.version === new URL(target).searchParams.get("version")) {
          for (const row of data.agents) {
            const label = document.querySelector('[data-domain="' + row.domain + '"]');
            if (label) label.textContent = row.state;
          }
          message.textContent = data.agents.map(row => row.name + ": " + row.state).join(" · ");
        }
      }
    } catch { /* The submitted request still provides the final report. */ }
    if (active) timer = setTimeout(refresh, 800);
  }
  timer = setTimeout(refresh, 300);
  try {
    const response = await fetch(target, {method: "POST"});
    if (response.status === 429) throw new Error("Investigation capacity is full. Retry shortly.");
    if (response.status === 409) throw new Error("Shipment records changed. Reload the case and retry.");
    if (!response.ok) throw new Error("Investigation failed. Reload the case and retry.");
    const result = new DOMParser().parseFromString(await response.text(), "text/html");
    document.title = result.title;
    document.body.replaceWith(result.body);
    window.scrollTo(0, 0);
  } catch (error) {
    message.textContent = error.message;
  } finally {
    active = false;
    clearTimeout(timer);
    controller.abort();
    delete form.dataset.busy;
    buttons.forEach(button => { button.disabled = false; });
  }
});
