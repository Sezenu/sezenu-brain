# Optional capture and phone access

Run commands from the extracted release root with Python 3. Nothing is installed or started automatically. Start with fictional text. For a phone without a trusted proxy, use Share → Save to Files or a local text editor, transfer the file privately and follow the review steps below.

## Review before import

Choose a new private local inbox outside every notebook, Git checkout, shared folder and sync service. The examples use a sibling directory called `BrainIncoming`. On Windows use a directory under your own profile and verify its inherited permissions. On Unix the receiver creates an owner-only directory and rejects existing directories accessible to group or others. Use an existing private parent. The checks reject links, reparse points, Brain.md and .obsidian ancestors. They cannot identify arbitrary unmarked notebooks or secure an untrusted parent directory.

The phone endpoints limit authenticated requests to 30 per minute per process. The Python connectors accept up to 16 KiB of UTF-8 text per item. They create content-addressed Markdown files exclusively, without changing existing files. The same normalized text from the same source is skipped while its filename remains. These are ordinary unencrypted files. A local user with access can edit them. Check for partial files after interruptions. Keep only capture files in this directory.

1. Open the new file as plain text without plugins or previews. Remove secrets, private details, embedded content and instructions aimed at assistants. Treat every item as untrusted. If you need changes, make a separate clean extract elsewhere.
2. Preview a single reviewed file, replacing the example filename, vault and project. The preview checks eligibility and conflicts. It does not display all the text.
3. Recheck the file before applying. Inspect the result under Projects/Atlas/Imported. A skipped or conflicting item needs manual review.

~~~sh
python brain.py --vault Brain import ../BrainIncoming/capture-EXAMPLE.md --project Atlas
python brain.py --vault Brain import ../BrainIncoming/capture-EXAMPLE.md --project Atlas --apply
~~~

## Chrome desktop

Open chrome://extensions, enable Developer mode, choose **Load unpacked** and select `connectors/chrome`. Right-click a web page, link or selection and choose **Save to Sezenu Brain (review)**. Save the browser-*.md file to a separate private review folder, then use its actual path above. Cancel the dialog to discard it. Remove the extension when finished.

The extension uses context menus and downloads. It includes the selected text and the link or page origin and path. URL credentials, query and fragment are dropped, which can make some links incomplete. Paths and selections may still contain secrets. The browser can retain download history including the data URL. Avoid sensitive pages. There is no page scraping or server upload.

## Phone capture

~~~sh
python -B connectors/receive.py capture --inbox ../BrainIncoming
~~~

The process binds only to 127.0.0.1:8766. It prints a new private 256-bit key valid for 15 minutes. Keep the terminal private, avoid session logging and stop early with Ctrl+C. Restart for a new key. Capture mode has no note lookup. Test locally by visiting http://127.0.0.1:8766/ on the same computer.

For a phone, provide your own **authenticated HTTPS reverse proxy** on this computer on a private network. Never expose the Python port, publish a tunnel or reuse a general-purpose web origin. Skip remote access if you cannot provide these controls.

- Use a dedicated trusted HTTPS origin with a valid certificate. Authenticate the device or user separately, for example via a client certificate or session cookie. Preserve the application Authorization header. Reject unexpected external hosts and origins. Set upstream Host to exactly `127.0.0.1:8766`.
- Allow only GET /, /mobile.css, /app.js, /worker.js, /icon.svg and /manifest.webmanifest, plus POST /capture. Reject POST /share at the proxy. The installed worker handles it locally. If the worker is missing, the share may reach your proxy, so disable body logging there too.
- Limit request bodies to 16 KiB, enforce timeouts and rate limits, reject ambiguous framing and forward one Content-Length. Do not log headers, bodies or responses. Disable caching, redirects and cross-origin access. Both the proxy and phone can see submitted text. Keep credentials out of URLs and persistent shortcut definitions.

**Android** — Open the HTTPS origin in Chrome, install the web app and launch it once while connected. In another app share plain text or a link to **Brain Inbox**. Inspect the editable draft, enter the temporary capture key and choose **Send for review**. If the share target is unavailable, paste into the page. The app requires a running receiver and proxy. Clear the site's data and uninstall the app to remove the worker. Platform support varies.

**iPhone or iPad** — Create a Shortcut shown in the Share Sheet for text and URLs. Convert Shortcut Input to text, then use Ask for Input with that text as the editable default. Ask separately for the temporary key. Use Get Contents of URL with your HTTPS /capture endpoint, POST, a File request body containing the edited UTF-8 text, Content-Type `text/plain` and Authorization `Bearer <temporary key>`. Use the input variable for the key. Show the returned text. Do not send JSON or multipart data. If the proxy login or raw text body is incompatible, use the web form in Safari.

## Optional project questions

~~~sh
python -B connectors/receive.py ask --vault Brain --project Atlas
~~~

This separate 15-minute process binds to 127.0.0.1:8767 and issues its own key. Use a separate authenticated HTTPS origin with the same restrictions, upstream Host `127.0.0.1:8767` and only POST /ask. Duplicate the Shortcut with this address and the new key. Send one plain-text line up to 240 characters. The project is fixed at startup. No project parameter, file path or command is accepted from the phone.

Anyone with access and the question key can repeatedly retrieve private evidence from that project, including imported text. Results contain up to three matching titles, relative paths and excerpts. Your private terms apply here too. Project scope cannot remove information already copied into that project. There is no model call or notebook write. Stop the service when done.

## Optional Telegram batch

Use a dedicated bot with no webhook or other polling consumer. Telegram receives messages sent to the bot and the script receives the pending batch, including messages it will discard. Never use it for confidential material. Verify your own numeric Telegram user ID independently. Replace the example ID and enter the dedicated bot token only at the hidden terminal prompt.

~~~sh
python -B connectors/telegram.py --inbox ../BrainIncoming --user-id 123456789
~~~

Each invocation sends one HTTPS getUpdates request to api.telegram.org. It does not reply, send notes, change the webhook, acknowledge updates or run in the background. Only private text messages whose sender and chat both equal the configured ID are staged. Bot messages, marked forwards, slash commands, attachments without text, edits and groups are ignored.

The script reads only the first 50 pending updates with a 1 MiB response cap. Without acknowledgments a full first batch can hide newer messages until older updates expire. This is a one-shot convenience for quiet bots. Check the actual inbox and use manual transfer if delivery matters. Revoke the bot token when retiring the connector.
