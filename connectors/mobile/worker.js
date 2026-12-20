self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "POST" || req.url !== self.location.origin + "/share") return;
  event.respondWith((async () => {
    const form = await req.formData();
    const text = ["title", "text", "url"].map(k => form.get(k))
      .filter(v => typeof v === "string" && v.trim()).join("\n");
    const page = await fetch("/", {redirect: "error", cache: "no-store"});
    if (!page.ok) return page;
    const html = await page.text();
    const escaped = text.replaceAll("&", "&amp;").replaceAll("<", "&lt;");
    return new Response(html.replace("</textarea>", () => escaped + "</textarea>"), {
      headers: {"Content-Type":"text/html; charset=utf-8", "Cache-Control":"no-store",
                "Content-Security-Policy":"default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
                "Referrer-Policy":"no-referrer"}
    });
  })());
});
