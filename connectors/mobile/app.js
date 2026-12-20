const text = document.querySelector("#text");
const key = document.querySelector("#key");
const statusLine = document.querySelector("#status");
const send = document.querySelector("#send");
navigator.serviceWorker.register("/worker.js").catch(() => {
  statusLine.textContent = "Share target unavailable. Paste text instead.";
});
send.onclick = async () => {
  if (!text.value.trim() || new TextEncoder().encode(text.value).length > 16384 || !key.value.trim()) {
    statusLine.textContent = "Enter the key and up to 16 KiB of text.";
    return;
  }
  send.disabled = true;
  text.readOnly = true;
  const secret = key.value.trim();
  key.value = "";
  try {
    const response = await fetch("/capture", {
      method: "POST", redirect: "error", mode: "same-origin",
      headers: {"Authorization":"Bearer " + secret, "Content-Type":"text/plain;charset=UTF-8"},
      body: text.value
    });
    if (!response.ok || await response.text() !== "Received for review.") throw Error();
    text.value = "";
    statusLine.textContent = "Received for desktop review.";
  } catch {
    statusLine.textContent = "Delivery unconfirmed. Check the inbox, proxy and key.";
  } finally {
    send.disabled = false;
    text.readOnly = false;
  }
};
