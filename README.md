<p align="center"><img width=60% src="docs/header.png"></p>

> Automated generation of Apple's iCloud emails via HideMyEmail.

_You do need to have an active iCloud+ subscription to be able to generate iCloud emails..._

<p align="center"><img src="docs/example.png"></p>

## Usage

You can get prebuild binaries for Windows & ARM Macs from the [releases page](https://github.com/rtunazzz/hidemyemail-generator/releases). Follow the guide steps 1 & 2 below if you'd like to run it from source, otherwise you can skip to the 3rd step - set your cookie and run.

Apple allows you to create 5 * # of people in your iCloud familly emails every 30 mins or so. From my experience, they cap the amount of iCloud emails you can generate at ~700.

## Setup
> Python 3.12+ is required!

1. Clone this repository

```bash
git clone https://github.com/rtunazzz/hidemyemail-generator
```

2. Install requirements

```bash
pip install -r requirements.txt
```

3. [Save your cookie string](https://github.com/rtunazzz/hidemyemail-generator#getting-icloud-cookie-string)

   > You only need to do this once 🙂

4. You can now run the gen with:


**on Mac:**

```bash
python3 main.py
```

**on Windows:**

```bash
python main.py
```

## Getting iCloud cookies

The generator looks for cookies in two files (in order): `cookie.json` first, then `cookie.txt`. Use whichever format is more convenient — both work.

### Option A: JSON cookies (recommended)

Most modern cookie-export extensions (e.g. [EditThisCookie](https://chrome.google.com/webstore/detail/editthiscookie/fngmhnnpilhplaeedifhccceomclgfbg) or [Cookie-Editor](https://cookie-editor.com/)) can export the active cookies for a tab as a JSON array. This is the easiest format to work with and the one most extensions default to.

1. Install a cookie-export extension such as **EditThisCookie** or **Cookie-Editor**.
2. Navigate to [iCloud settings](https://www.icloud.com/settings/) and log in.
3. Open the extension and choose **Export → JSON** (Cookie-Editor) or set the export format to JSON in EditThisCookie's settings, then export.
4. Save the exported JSON into a file named `cookie.json` next to `main.py`.

The file should look something like [`cookie.example.json`](./cookie.example.json):

```json
[
  { "name": "X-APPLE-WEBAUTH-USER", "value": "xxxxxx", "domain": ".icloud.com" },
  { "name": "X-APPLE-WEBAUTH-TOKEN", "value": "xxxxxx", "domain": ".icloud.com" }
]
```

A simple `{"name": "value"}` object map is also accepted:

```json
{
  "X-APPLE-WEBAUTH-USER": "xxxxxx",
  "X-APPLE-WEBAUTH-TOKEN": "xxxxxx"
}
```

### Option B: Plain-text cookie string

If you prefer the original format:

1. Download [EditThisCookie](https://chrome.google.com/webstore/detail/editthiscookie/fngmhnnpilhplaeedifhccceomclgfbg).
2. Go to [EditThisCookie settings](chrome-extension://fngmhnnpilhplaeedifhccceomclgfbg/options_pages/user_preferences.html) and set the preferred export format to `Semicolon separated name=value pairs`.

   <p align="center"><img src="docs/cookie-settings.png" width=70%></p>

3. Navigate to [iCloud settings](https://www.icloud.com/settings/) and log in.
4. Click the EditThisCookie extension and export cookies.

   <p align="center"><img src="docs/export-cookies.png" width=70%></p>

5. Paste the exported cookies into a file named `cookie.txt` (see [`cookie.example.txt`](./cookie.example.txt)).

## Troubleshooting

### `Attempt to decode JSON with unexpected mimetype:` / empty response

iCloud occasionally responds with a non-JSON body (empty, an HTML login page, or a redirect). Starting in this fork, the generator now prints the actual HTTP status code, content-type and a body excerpt so you can see _why_ iCloud rejected the request — usually one of:

- **Cookies are expired** — re-export `cookie.json` from a freshly logged-in iCloud session.
- **No iCloud+ subscription** on the Apple ID. HideMyEmail requires iCloud+.
- **Wrong API shard.** The script defaults to `p68-maildomainws.icloud.com`. Some accounts live on a different shard (e.g. `p65-`, `p72-`). Open https://www.icloud.com/icloudplus/ in your browser, open DevTools → Network, trigger a HME action, and copy the host from the request URL. Then run the script with that host:

  ```bash
  ICLOUD_HME_HOST=p65-maildomainws.icloud.com python3 main.py
  ```

### Overriding `dsid` / `clientId`

The script automatically extracts both values from your cookies when possible:

- `dsid` is read from the `d=` field of the `X-APPLE-WEBAUTH-USER` cookie value.
- `clientId` is read from the top-level `X-APPLE-WEB-ID` cookie if present, otherwise from the suffix of the session keybag cookie `X_APPLE_WEB_KB-<WEB_ID>`.

If iCloud still complains, you can override either value explicitly:

```bash
ICLOUD_DSID=123456789 ICLOUD_CLIENT_ID=XXXX python3 main.py
```

Both can also be read from the URL of any authenticated iCloud API call in your browser's Network tab.

# License

Licensed under the MIT License - see the [LICENSE file](./LICENSE) for more details.

Made by **[rtuna](https://twitter.com/rtunazzz)**.
