chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "review", title: "Save to Sezenu Brain (review)",
    contexts: ["selection", "page", "link"],
    documentUrlPatterns: ["http://*/*", "https://*/*"]
  });
});

chrome.contextMenus.onClicked.addListener(info => {
  if (info.menuItemId !== "review") return;
  const url = new URL(info.linkUrl || info.pageUrl);
  if (!["http:", "https:"].includes(url.protocol)) return;
  const source = url.origin + url.pathname;
  const quote = (info.selectionText || "").replace(/\r\n?/g, "\n").split("\n")
    .map(line => "    " + line).join("\n");
  const text = "# Untrusted browser capture\n\n    " + source + "\n\n" + quote + "\n";
  chrome.downloads.download({
    url: "data:text/markdown;charset=utf-8," + encodeURIComponent(text),
    filename: "browser-" + crypto.randomUUID().replaceAll("-", ".") + ".md", saveAs: true,
    conflictAction: "uniquify"
  });
});
