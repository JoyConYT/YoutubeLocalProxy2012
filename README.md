# YouTube Proxy for Android — Legacy 4.1.23 Fork

An Android HTTP proxy that provides legacy YouTube Data API-style Atom feeds and
redirects supported playback requests to YouTube's media servers. It is designed
to run on-device, including older phones. Video data is streamed directly from
YouTube; the app does not download or transcode video.

> **Fork note.** This is a fork of
> [Basket5125/YoutubeLocalProxy](https://github.com/Basket5125/YoutubeLocalProxy)
> that keeps the 2013-era **YouTube 4.1.23** Android client working. It ships
> patched, signed APKs for both the client and the proxy, plus the patch files
> for the client and the patched proxy source. Upstream remains the place for
> the proxy itself; the fork-specific work is the client compatibility and
> playback path described below.

## What this fork changes

The bundled APKs are built from **YouTube Proxy 0.5** and the classic
**YouTube 4.1.23** client. The patches are:

**YouTube 4.1.23 (`com.google.android.youtubeold`)**

- All legacy GData traffic goes to the on-device proxy at
  `http://127.0.0.1:8080`, using `encodedAuthority()` so the `host:port` pair
  survives URI parsing.
- Device registration goes to
  `http://127.0.0.1:8080/youtube/accounts/registerDevice`.
- The GData request builder no longer upgrades the local proxy URI to `https`,
  so signing in, the account menu, and the signed-in feeds all work.
- `targetSdkVersion` is raised to 24 and `android:usesCleartextTraffic="true"`
  is set, so HTTP to localhost is allowed on modern Android.
- In-app search is fixed: the `android.app.default_searchable` component is now
  an absolute class name (the package rename used to break the search intent),
  and the searchable suggestion authority matches the manifest provider.

**Proxy (`net.truehosting.ytproxy`)**

- `android:usesCleartextTraffic="true"` — the targetSdk 33 build was silently
  blocking every HTTP request to an Invidious instance, which is why it always
  fell back to token-gated googlevideo links.
- **360p playback now prefers an Invidious progressive MP4.** Both the explicit
  `height=360` path and the default 360p path call
  `InvidiousLookup.progressiveUrl()` and redirect there before asking YouTube.
  If the instance cannot answer, the old YouTube path is used.
- **Dead progressive links are skipped.** Before a stream URL is handed to the
  player, the proxy asks for its first byte (`Range: bytes=0-0`). An instance
  whose link answers 401/403 or times out loses the lookup race, and a cached
  link is checked again before the redirect. This is what fixes the legacy
  client's **"Connection to server lost. Touch to retry."** screen when a
  public instance's media host starts requiring authentication.
- **Signed-in account feeds.** Using the proxy's real web cookie session, the
  proxy serves the account's subscriptions
  (`/feeds/api/users/default/subscriptions`, paged), the Channel Feed activity
  river (`/feeds/api/users/default/river`), and
  `/feeds/api/users/default/newsubscriptionvideos`. Every river event carries
  its own `yt:groupId`, so the client lists all of the events rather than just
  the first.
- **Legacy categories document.** `/schemas/2007/categories.cat` returns the
  `app:categories` Atom service document with the YouTube category terms.
- **`/search?q=...`** is registered as an alias of the existing Innertube search
  handler. The original GData route still works:
  `/feeds/api/videos?q=...`.
- Working defaults are baked into `assets/config.json`:
  `"playback_mode": "360p"` and
  `"invidious_instance": "http://109.66.233.145"`.
- The APK is re-aligned because targetSdk 33 requires `resources.arsc` to be
  stored uncompressed and on a 4-byte boundary.

The short version of why this was needed: without a PO token YouTube serves the
first minute of most adaptive streams and then answers `403`. Invidious instances
proxy the whole progressive 360p MP4, so the old client gets a plain
`200/206 video/mp4` response and can play and seek normally. Direct YouTube
links and the experimental 720p mux still hit the PO-token limit, so 360p
progressive is the reliable path.

## Ready-to-install APKs

Download both APKs from the
[v1.2 release](https://github.com/JoyConYT/YoutubeLocalProxy2012/releases/tag/v1.2):

| File | Package | Built from |
| --- | --- | --- |
| `youtube_patched_signed.apk` | `com.google.android.youtubeold` | YouTube 4.1.23, targetSdk 24 |
| `ytproxy_patched_signed.apk` | `net.truehosting.ytproxy` | YouTube Proxy 0.5 |

Checksums (MD5):

```text
132d7f9662d6136ea8f622da758dceff  youtube_patched_signed.apk
e462bd747aec31f32e3fbc65c46247d0  ytproxy_patched_signed.apk
```

Both APKs are signed with a local test key (`ytpatch`). The keystore is not
committed to this repository. If you rebuild with a different key, uninstall the
previous build first (that clears app data); `adb install -r` only updates an APK
with the same signing key.

## Quick start

1. Connect the phone with USB debugging enabled.
2. Install the patched YouTube client:

   ```sh
   adb install -r youtube_patched_signed.apk
   ```

   The patched client uses the package `com.google.android.youtubeold`, so it can
   coexist with the stock YouTube app. If a differently signed build of that
   package is already installed, uninstall it first; that wipes the app's data.

3. Install the proxy. If the author-signed upstream proxy is already installed,
   Android will refuse the update because the signatures differ. Uninstall it
   once:

   ```sh
   adb uninstall net.truehosting.ytproxy   # first install only
   adb install ytproxy_patched_signed.apk
   ```

   The working settings are baked in, so nothing needs to be re-entered after the
   uninstall.

4. Open **YouTube Proxy** and leave **Proxy enabled** on. The server listens on
   port `8080`.
5. Open YouTube and browse. Feeds, search, watch pages, and 360p playback should
   work over the local proxy.

To test the proxy from the host:

```sh
adb forward tcp:18080 tcp:8080

# search (new alias)
curl -s "http://127.0.0.1:18080/search?q=injustice+3+trailer&max-results=3"

# legacy GData search (same handler)
curl -s "http://127.0.0.1:18080/feeds/api/videos?q=injustice+3+trailer"

# a playback redirect; expect 302 to an Invidious MP4
curl -sD - -o /dev/null "http://127.0.0.1:18080/video/dQw4w9WgXcQ"
```

## Search API

The proxy exposes the same search twice:

```text
GET /search?q=search+terms
GET /feeds/api/videos?q=search+terms
```

Both return the legacy GData Atom feed (`application/atom+xml`), the format the
4.1.23 client parses. Supported parameters:

| Parameter | Meaning |
| --- | --- |
| `q` | Search terms (required) |
| `max-results` | Results per page, default 20, up to 50 |
| `limit` | Alias for `max-results` |
| `start-index` | 1-based index of the first result |

`/search` was added in this fork as a route alias; it uses the exact same
`InnertubeEndpoint("search")` code as the GData path, so pages, caching, and
continuation links behave the same.

## Playback in this fork

- **Default:** 360p video with audio. The proxy asks the configured Invidious
  instance for `/api/v1/videos/{id}?local=true` and redirects the client to the
  progressive `formatStreams[0]` URL (`itag 18`). The instance serves the file;
  the phone does not download or transcode it.
- **720p / mux:** the upstream experimental mode is still present, but YouTube's
  adaptive streams need a proof-of-origin token for more than the first minute.
  When the proxy cannot verify the full stream, it falls back to 360p. This is
  expected, not a regression.
- **Invidious instance:** the baked default is `http://109.66.233.145`. Public
  instances die often; change the instance in **Settings → Playback** or edit
  `invidious_instance` in `config.json`. The instance list fallback is
  `http://144.31.189.129/notPipe.json`.

If a video does not start, check what the proxy returned:

```sh
adb logcat -s ProxyServer Invidious VideoRedirect Mp4Mux
```

## Verified on-device

The two release APKs were tested together on the same Android device, with the
proxy listening on port `8080`:

- Home, search, watch pages, and related videos load through the local proxy.
- 360p playback returns `200`/`206` from the Invidious progressive MP4 and can
  seek normally.
- In-app search submits from both the stock Samsung keyboard and a custom
  keyboard, and results show thumbnails, channels, ages, and view counts.
- `/search` returns `application/atom+xml` with the same entries as the legacy
  `/feeds/api/videos?q=` route.
- Signing in works, the account menu shows **Sign out**, the account page shows
  the signed-in address, and channel pages show subscriber, view and upload
  counts.
- The guide lists the account's subscribed channels; the Channel Feed shows all
  events from the subscription river, with working thumbnails, durations and
  titles. The subscriptions feed pages correctly through all 104 channels.
- `/schemas/2007/categories.cat` returns HTTP 200 with the `app:categories`
  document.

## Rebuilding the APKs

These instructions rebuild the two APKs with `apktool`. The proxy Java source
is also in this repository and already contains the fork changes. The YouTube
side is shipped as the small set of changed files in `patches/youtube/`, not as
a full decompiled tree.

### Prerequisites

- JDK 11 or 17.
- [apktool](https://apktool.org/) 3.0.x, as `apktool.jar` in the repository
  root.
- [uber-apk-signer](https://github.com/patrickfav/uber-apk-signer) 1.3.x for
  v1/v2/v3 signing, as `uber-apk-signer.jar` in the repository root.
- Android platform-tools (`adb`).
- A keystore. To create the same kind of local test key:

  ```sh
  keytool -genkeypair -keystore ytpatch.keystore -alias ytpatch \
    -storepass android -keypass android -keyalg RSA -keysize 2048 \
    -validity 10000 \
    -dname "CN=YouTubeLocalPatch, OU=Local, O=Local, C=US"
  ```

### YouTube 4.1.23

Start from a stock YouTube 4.1.23 APK and copy the fork patch files over the
decompiled tree:

```sh
apktool d youtube_4.1.23.apk -o youtube_4.1.23
cp -a patches/youtube/. youtube_4.1.23/

java -jar apktool.jar b youtube_4.1.23 -o youtube_patched.apk

jarsigner -keystore ytpatch.keystore -storepass android -keypass android \
  -signedjar youtube_patched_signed.apk youtube_patched.apk ytpatch

adb install -r youtube_patched_signed.apk
```

`targetSdkVersion` is 24, so the `resources.arsc` alignment rule that applies to
targetSdk 30+ does not block installation.

### Proxy

The Java source is in `app/`; the Gradle build below produces the same fork
changes. To rebuild the released APK with `apktool`, decompile the release APK
first:

```sh
apktool d ytproxy_patched_signed.apk -o ytproxy_decomp
```

The proxy is targetSdk 33, so `resources.arsc` must be stored uncompressed and
4-byte aligned. `apktool` stores it uncompressed but does not align it; run the
helper, then sign with `--skipZipAlign`:

```sh
java -jar apktool.jar b ytproxy_decomp -o ytproxy_patched.apk

python3 tools/align_apk.py ytproxy_patched.apk ytproxy_aligned.apk

java -jar uber-apk-signer.jar -a ytproxy_aligned.apk \
  --ks ytpatch.keystore --ksAlias ytpatch \
  --ksPass android --ksKeyPass android \
  --skipZipAlign --overwrite

adb install -r ytproxy_aligned.apk
```

If you have Android SDK build-tools, `zipalign -p -f 4` can be used instead of
the Python helper; signing is still done afterwards.

### Patch map

| Target | File | Change |
| --- | --- | --- |
| YouTube APK | `patches/youtube/AndroidManifest.xml` | `targetSdkVersion 24`, `usesCleartextTraffic="true"`, absolute `default_searchable` component |
| YouTube APK | `patches/youtube/res/xml/searchable.xml` | suggestion authority → `com.google.android.youtubeoldoldold.SuggestionProvider` |
| YouTube APK | `patches/youtube/smali/.../GDataRequestFactory.smali` | `https` → `http`; authority → `127.0.0.1:8080` via `encodedAuthority()` |
| YouTube APK | `patches/youtube/smali/.../GDataRequest.smali` | signed-in requests keep the local `http://127.0.0.1:8080` URI instead of upgrading it to `https` |
| YouTube APK | `patches/youtube/smali/.../core/b/j.smali` | `registerDevice` URLs → `http://127.0.0.1:8080/youtube/accounts/registerDevice` |
| Proxy APK | `AndroidManifest.xml` | `usesCleartextTraffic="true"` |
| Proxy APK | `smali/com/viitube/proxy/VideoRedirectEndpoint.smali` | 360p paths try `InvidiousLookup.progressiveUrl()` before YouTube |
| Proxy APK | `smali/com/viitube/proxy/ProxyServer.smali` | register `/search`, the account feed routes, and `/schemas/2007/categories.cat` |
| Proxy APK | `smali/com/viitube/proxy/ChannelEndpoint.smali` | subscriptions, river and new-subscription-videos feeds; per-event `yt:groupId` |
| Proxy APK | `smali/com/viitube/proxy/CategoriesDocumentEndpoint.smali` | legacy `app:categories` document |
| Proxy APK | `assets/config.json` | baked `playback_mode` and `invidious_instance` defaults |
| Proxy APK | `resources.arsc` | stored uncompressed and 4-byte aligned before signing |
| Proxy source | `app/src/main/java/com/viitube/proxy/ProxyServer.java` | `/search`, account feed and categories routes |
| Proxy source | `app/src/main/java/com/viitube/proxy/ChannelEndpoint.java` | subscriptions, river and new-subscription-videos feeds |
| Proxy source | `app/src/main/java/com/viitube/proxy/CategoriesDocumentEndpoint.java` | legacy `app:categories` document |
| Proxy source | `app/src/main/java/com/viitube/proxy/VideoRedirectEndpoint.java` | 360p prefers the Invidious progressive file |
| Proxy source | `app/src/main/AndroidManifest.xml` | `usesCleartextTraffic="true"` |
| Proxy source | `app/src/main/assets/config.json` | baked `playback_mode` and `invidious_instance` defaults |

## Known limitations of this fork

- Deep links such as `vnd.youtube:VIDEO_ID` still show a network error: the
  proxy does not serve the `/watch` HTML page. Open videos from the home feed,
  search results, or related videos instead.
- Comments return HTTP `500` on a few videos. Playback and search are unaffected.
- 720p muxing is best-effort and can fall back to 360p because of the PO-token
  limit described above.
- The baked Invidious instance is a public host and may go down. Point the
  setting at an instance you trust.
- The APKs are signed with a local test key. Do not use them for anything
  security-sensitive, and uninstall the upstream-signed proxy before installing
  this build.
- YouTube is a trademark of Google LLC. This project is not affiliated with or
  endorsed by Google. The patched YouTube APK is provided for personal
  preservation/testing; distribute it only where you have the right to do so.

## Features

- Innertube-backed search, channel profiles, uploads, playlists, related videos,
  and comments.
- Playlist queues and playing the next video by itself, for the protobuf API.
- YouTube Data API v3-backed popular feeds and optional upload metadata.
- Playback redirects for supported progressive MP4 formats.
- A second API for the 2015-2016 YouTube Android apps: the protobuf Innertube
  API (`/youtubei/v1/...`), see below.
- Local HTTP server on port `8080`, with an optional rooted-device redirect
  from port `80`.
- English app interface.

Some legacy endpoints are placeholders. YouTube can change or restrict Innertube
responses, and playback may not work when a format requires a signature that
cannot be resolved by this app.

## Requirements

- Android 2.3 (API 9) or newer.
- JDK 11 or 17.
- Android SDK with Android SDK Platform 33 and Build Tools installed.
- Internet access to download Gradle and Maven dependencies on the first build.

The Gradle Wrapper pins Gradle 7.5. The Android Gradle Plugin is 7.4.2.

## Build a release APK

Upstream prebuilt proxy APKs are on the upstream releases page. For the two
patched APKs used by this fork (including the `resources.arsc` alignment step),
see [Rebuilding the APKs](#rebuilding-the-apks) above. To build the proxy from
the upstream Gradle project instead:

On macOS or Linux:

```sh
./gradlew :app:assembleRelease
```

The build runs on Gradle 7.5, which reads the build files with the JDK it is
started with and understands JDK 17 at the newest. On a machine whose default
`java` is newer than that, the build stops at "Unsupported class file major
version"; point it at an older JDK for that run:

```sh
JAVA_HOME=/path/to/jdk-11 ./gradlew :app:assembleRelease
```

On Windows:

```bat
gradlew.bat :app:assembleRelease
```

Its dexer (D8 4.0.52) fails with a `NullPointerException` on an **anonymous inner class that
holds on to the instance around it** - a listener written as `new View.OnClickListener() { ... }`
inside an activity. Write those as named `static` classes that take what they need in their
constructor; the error names the class (`MainActivity$2.class: D8: java.lang.NullPointerException`)
and whether it shows at all depends on the JDK the build runs on, so it can pass here and fail on
the next machine. Lambdas are fine: they do not become classes of their own.

The unsigned APK is written to:

```text
app/build/outputs/apk/release/app-release-unsigned.apk
```

The generated release APK is **not signed**. Sign it with your own private
release keystore before distributing it. Never commit the keystore or its
passwords to this repository. For local testing, build the debug variant with
`./gradlew :app:assembleDebug`.

To install a signed APK using Android Debug Bridge:

```sh
adb install path/to/signed.apk
```

## Run the proxy

Install and launch the app, then leave **Proxy enabled** turned on. By default,
the HTTP server listens on port `8080`.

On a rooted device, the service can try to redirect local port `80` to `8080`.
Root is only used to add or remove this iptables rule; the HTTP server itself
does not require root. If root access is unavailable, the redirect is skipped
and the proxy remains available on port `8080`; configure the client to use
`http://127.0.0.1:8080`. From another device on the same network, use the Android
device's LAN IP, for example:

```text
http://192.168.1.25:8080
```

For HTTP 500 errors, inspect the proxy's server-side exception with:

```sh
adb logcat -s ProxyServer
```

After an app crash, the next launch offers to send a report. Nothing is uploaded
unless **Send logs** is selected. A report includes the crash stack, bounded
YouTube HTTP request/response logs, app version, device model, and Android
version. API keys, visitor data, and request signatures are redacted. Reports
are stored locally until upload succeeds; selecting **Not now** keeps them on
the device. The HTTPS host can see the sender's IP address while handling an
upload.

## Video search

Video search (`/feeds/api/videos?q=`) supports `start-index` and `max-results`
(default 20, up to 50) and links the next page; while one page is shown, the
next page and its metadata are loaded in the background. The same handler is
also reachable at `/search?q=` in this fork. Loaded search pages,
playlist pages and uploads are kept in memory for 10-30 minutes, so later pages
continue where the previous request stopped. Finished feeds are cached on disk:
search 30 minutes, uploads and activity 10 minutes, playlists 15 minutes,
channel playlists 30 minutes.

Example endpoints:

```text
/feeds/api/videos?q=search+terms
/search?q=search+terms
/feeds/api/users/UC_CHANNEL_ID
/feeds/api/users/UC_CHANNEL_ID/uploads
/feeds/api/users/UC_CHANNEL_ID/playlists
/feeds/api/users/UC_CHANNEL_ID/playlists/PLAYLIST_ID
/feeds/api/playlists/PLAYLIST_ID
/feeds/api/videos/VIDEO_ID/related
/feeds/api/videos/VIDEO_ID/comments
/feeds/api/standardfeeds/US/most_popular
/feeds/api/standardfeeds/US/most_popular?category=10
/feeds/api/videoCategories
/feeds/api/channels?q=music
/feeds/api/users/UC_CHANNEL_ID/activity
/feeds/api/events?author=UC_CHANNEL_ID
/video/VIDEO_ID
```

Popular-video feeds can be filtered by a YouTube video category ID or category
name, for example `category=10` or `category=Music`. With a YouTube Data API v3
key, the proxy requests `videos.list` with `chart=mostPopular` and
`videoCategoryId` (cached for a day). Without a key, or when the Data API fails,
the feed comes from Innertube (cached for an hour); YouTube's Trending page no
longer exists, so the proxy lists the most viewed videos uploaded this week and
adds a music video from the region's "Trending 20" chart (YouTube Music) as
every fifth entry. The Music category uses
the region's "Top 100 Music Videos" chart, and other categories list the most
viewed videos of this month matching the category name. Live streams and Shorts
are left out. Legacy chart names (`top_rated`, `most_viewed`,
`recently_featured`, ...) and paths without a region return the same feed. When
YouTube cannot be reached, the last feed is served, or an empty feed if there is
none. The proxy also accepts legacy category
paths such as `/feeds/api/standardfeeds/PL/most_popular_Autos`. The category
catalog is available at `/feeds/api/videoCategories`. Channel search accepts
`q`, channel activity (`/feeds/api/events?author=`, as requested by the legacy
apps' channel Activity tab, or `/feeds/api/users/ID/activity`) returns the seven
newest uploads as `video_uploaded` events with an embedded video entry, and
`/feeds/api/charts/live/events/live_now` returns live videos.

Channel upload feeds are read from the channel's `UU` uploads playlist, so they
include Shorts and past live streams in upload order; the Videos tab is used as a
fallback. Playlist feeds follow yt2009's layout: channel playlist entries link to
`/feeds/api/users/ID/playlists/PLAYLIST_ID`, and playlist feeds start with the
playlist title, author, video count and thumbnail, followed by video entries with
`yt:position`. Both playlist routes support `start-index` and `max-results`.
Usernames and handles are resolved to channel IDs. Channel search results are cached for
30 minutes and include the subscriber count, avatar and uploads/playlists links,
so clients do not need to load every profile; profiles
(`/feeds/api/users/ID`, also `/feeds/api/channels/ID`) are cached for an hour.
Activity entries show the channel name, not its ID.

The **Playback format** setting controls all video redirect endpoints and takes
effect on the next video. It defaults to 360p video with audio; the other
options redirect to the best H.264 video-only stream up to 1080p, or to the
highest-bitrate AAC audio stream of the original audio track. When the selected
format is unavailable, the 360p stream is used.

**Experimental: 720p with audio.** YouTube offers 720p only as separate video and
audio streams. In this mode the proxy muxes the 720p H.264 video-only stream and
the AAC audio stream on the phone while the video plays, without transcoding.
Both streams are fragmented MP4: as in the DASH manifest Invidious builds from
the player's `adaptiveFormats`, the `initRange` and `indexRange` fields give the
stream header (`moov`) and its fragment index (`sidx`). For videos with up to 480
fragments (roughly 30 minutes), the proxy first reads every fragment header
(about 2 KB each, in parallel) and writes a classic MP4: one `moov` with complete
sample tables (`stts`, `ctts`, `stss`, `stsc`, `stsz`, `stco`) followed by the
raw samples of both tracks, interleaved every half second like YouTube's own
progressive MP4s (Samsung's Android 4.x player cannot buffer files with
5-10 second chunks). This plays on any Android version that
can decode 720p H.264 and seeks by index. Longer videos are sent as fragmented
MP4 (both headers merged into one file with two tracks, fragments in time order
with rewritten track and sequence numbers), which needs a player with fragmented
MP4 support. The file size is known up front, so the response has an exact
`Content-Length` and supports `Range` requests; a few chunks are downloaded
ahead. If muxing fails, the 360p stream is used.

Limitation: without a PO token (generated by YouTube's BotGuard script in a
browser, which this app cannot run), YouTube serves most adaptive stream URLs
only for about the first minute and answers HTTP 403 beyond that. Before muxing,
the proxy therefore checks that the end of both streams is reachable, trying
several clients (older ANDROID_VR versions sometimes get complete files, but
YouTube often answers them with a bot check). When no client gets complete
streams, the video plays in 360p instead of stopping after a minute. Diagnostics are logged under
the `Mp4Mux` tag (`adb logcat -s Mp4Mux VideoRedirect`). Redirects use `302` with
`Cache-Control: no-store` so players do not reuse a previous format's stream. Player responses
are kept in a bounded in-memory cache and cleared when the app task is removed
or the proxy service stops; they are not written to disk.

Work that does not belong on the answer path is kept off it: the request log of the crash
reporter and the disk copies of the protobuf answers are written by background threads (logging
a response used to hold up every YouTube call under one lock), the home feed looks up the most
viewed videos and the region's music chart at the same time instead of one after the other, and
the page after the one just answered is loaded in the background once a list has been scrolled.
Answers already built are kept in memory (96 of them), so scrolling back costs nothing.

Feeds wait at most two seconds for extra metadata (full descriptions, publish
dates, categories, like counts). Lookups still running after that finish in the
background and are cached (feed metadata for 24 hours, without stream URLs), so
the next request for the same videos is answered with complete data at once.
HTTPS connections are kept alive and responses are gzip-compressed. All dates
are written as UTC timestamps with milliseconds (`2024-05-01T15:00:00.000Z`),
the form legacy clients parse.

## Protobuf Innertube API (2015-2016 YouTube apps)

YouTube apps from about version 10 onwards no longer use the GData feeds; they
send protobuf requests to `/youtubei/v1/...`. The proxy answers these on the same
port, with the same data as the GData feeds:

| Request | Answer |
| --- | --- |
| `POST /youtubei/v1/browse` `FEwhat_to_watch` | Home. Apps from version 12 get one Home tab and navigate with the bottom bar (below); version 11 gets Home, Trending and Account tabs above the feed, older apps Home and Music. |
| `browse` `FEtrending`, `FEmusic` | The popular chart and the region's music chart. |
| `browse` `FEsubscriptions`, `FElibrary`, `FEaccount` | The pages behind the bottom bar's other items: links to the feeds this proxy serves, since signing in is not supported. |
| `browse` `UC...` (or `@handle`) | Channel header (avatar, banner, subscribers), latest uploads, Videos, Community (apps from version 11) and Playlists tabs. |
| `browse` `VL...` | Playlist header and up to 100 videos. |
| `POST /youtubei/v1/next` | Watch page: title, views, date, likes, description, channel with avatar and subscribers, related videos, the queue of the playlist the video is played from and what to play when it ends. |
| `POST /youtubei/v1/player` | Video details and the 360p MP4 stream (direct googlevideo.com URL). With the experimental 720p mode, the stream muxed by the proxy is added as itag 22. |
| `POST /youtubei/v1/search` | 20 results per page, with the channels and playlists YouTube found first; `SearchRequestParams.index` selects a page and a continuation token the next one. |
| `POST /youtubei/v1/guide`, `navigation/resolve_url` | Side menu; links to videos, channels, handles, playlists and searches. Apps from version 12 also get the bottom bar from the guide answer. |
| `GET /api/timedtext` | Subtitles: `type=list&v=ID` is the list of tracks, `v=ID&lang=xx` one track as the plain transcript XML. |
| `GET /feeds/api/videos/ID/captions` | The same tracks as the caption feed of the GData API, for the apps that ask for that. |
| `config`, `deviceregistration/v1/devices`, `c2dm/register3`, `device_204` | Start-up stubs. |

### The 2017 apps (version 12 and newer)

These apps ignore two of the messages the 2015-2016 apps used, so they are answered differently:

- **The bottom bar.** YouTube 12 navigates with the classic bar at the bottom of the screen
  (Home, Trending, Subscriptions, Library), not with tabs above the feed. The app takes it from
  the `guide` answer: an item with a `pivotBarRenderer` (field `117866661`), whose entries
  (`pivotBarItemRenderer`, `117501096`) each carry an identifier, a browse endpoint, a title and
  an icon - the app reads the icon without checking for null, so every entry has one
  (`PIVOT_HOME` 406, `PIVOT_TRENDING` 407, `PIVOT_SUBSCRIPTIONS` 408, `PIVOT_LIBRARY` 410).
  Only the `IconType` values this version has a drawable for are usable: the enum is in
  `ajlr.smali` and the drawables it maps to in `gsu.smali`, and an icon that is missing there is
  drawn as an empty image (`PIVOT_ACCOUNT` 411 is one of them, so the Account page uses
  `TAB_ACCOUNT` 69). The home
  answer then has a single tab, because the app only puts a tab strip above the feed when a
  browse answer has more than one tab. The app keeps the guide answer on disk, so the bar
  appears the next time the app starts.
- **The feed cards.** Home and Trending use `videoWithContextRenderer` (`89018663`, presenter
  `hzx`, layout `video_feed_entry`): a wide thumbnail with the duration over it, the title under
  it (field 1) and one line of "Channel - views - age" (field 2), with the watch endpoint in
  field 7 and the video id in field 14. The 2015-2016 apps keep the compact renderer, whose card
  is a small thumbnail next to the title.
- **The watch page.** Version 12 parses `videoMetadataRenderer` but has no view for it, which is
  why its watch page showed nothing but the related videos. It displays
  `slimVideoMetadataRenderer` (`119167901`) instead: title, the collapsed subtitle ("1.2M
  views"), the expanded subtitle (full view count and publish date), the buttons under the video
  (like with its count, dislike, share, add to), the channel row (`slimOwnerRenderer`, `119170535`, with avatar, name, subscriber
  count and subscribe button) and the description, which the app shows once the panel is
  expanded with the arrow next to the title.

Older apps keep the previous messages; the version comes from the request context, with the
`x-youtube-client-version` header as a fallback.

The message layouts come from the gdatav2innertube server. Its `.proto` files are
in `app/src/main/proto/`, and `tools/protoc_java.py` compiles them to plain Java
classes in `com.viitube.proxy.proto` (no protobuf library, so they run on Android
2.3). After changing a `.proto` file, run `python3 tools/protoc_java.py` and
commit the generated files. The encoding matches google-protobuf's: fields in
declaration order, proto3 defaults omitted, `optional` fields written when set.

Answers are cached for 10 minutes (watch pages) to an hour (home and charts).
Signing in, subscribing and rating are not supported.

### Endless lists

Search results, a channel's uploads and the related videos under a video are loaded in pages
while scrolling: when the last entry of a list is on screen, the app sends the continuation token
of that list back and appends what comes in. The token travels in the browse request's field 7,
the search request's field 8 and the `next` request's field 8; the answer is a
`continuationContents.sectionListContinuation` (renderer id `49399797`) in field 10 of a browse
answer, field 7 of a search answer and field 8 of a `next` answer, holding the next entries and,
unless the list ends there, the token after them.

The tokens are written by the proxy, not by YouTube: `vtp1|s|40|cats` means "the search for cats
from result 40 on", with `u` for a channel's uploads and `r` for related videos. Nothing is kept
per token, so they survive a restart of the proxy, and a token this proxy did not write is
answered with an empty message, which ends the list in the app. Lists stop after 1000 entries.
Search pages come from the search cache (the next page is already being loaded while one is
shown), uploads from the channel's uploads playlist, and related videos by following YouTube's
own continuations. The popular feeds (home, Trending, Music) are a fixed chart and are not paged.

## HTTPS on rooted devices

Newer YouTube apps refuse plain HTTP, so the proxy can also serve HTTPS on the
loopback interface. This only happens on a rooted device; without root nothing
is attempted and nothing on the device changes (the plain HTTP server runs as
before).

When `https_enabled` is set and root is available, on start the proxy:

- generates a self-signed certificate for `localhost` (SAN `localhost` and
  `127.0.0.1`) on first run, kept in the app's private storage. The key pair is
  created on the device, is never shipped in the APK, and never leaves the phone;
- runs an HTTPS server on `https_port` (default `8443`) using that certificate;
- redirects port `443` to `https_port` with `iptables`, so patched apps can reach
  `https://localhost`;
- copies the certificate into the system trust store as
  `/system/etc/security/cacerts/<hash>.0` so the app trusts the local server.

On stop it removes the `iptables` rule, stops the HTTPS server, and deletes the
certificate from the system trust store. Every install and removal is logged
under the `SystemCertStore` tag (`adb logcat -s SystemCertStore ProxyService`).
Start the proxy before opening YouTube so the app picks up the certificate.

Security notes: the certificate is a trust anchor while it is installed, so it is
removed again when the proxy stops rather than left on the device. The private
key stays in app-private storage; keep the device's root access trusted. On
Android 10+ the `/system` partition may be read-only even with root, so the
install can fail; the proxy then logs the failure and serves plain HTTP only.

## Configuration

The app itself has one screen: the switch that runs the proxy, and **Settings**. Settings opens
a list of categories - Playback, Watch page, Data, Storage - and each of them is a page of its
own, with its options and a line under each saying what it does. Settings are written to `files/config.json`, so they can also be pushed with
`adb push config.json /data/data/net.truehosting.ytproxy/files/config.json`.

**Invidious instance** in the app is optional; with one set, playback comes from it. The proxy
asks the instance for `/api/v1/videos/{id}?local=true`, which answers with links the instance
serves itself. YouTube rarely offers itag 22 (720p in one file) any more, so 720p is muxed here
from the instance's 720p H.264 stream and its AAC audio, the same way the experimental 720p mode
does - but the instance's links keep working past the first minute, which YouTube's own adaptive
links do not without a PO token. The single file the instance does have (usually 360p) is the
fallback and is what the app gets as the small format. The answer is used for both the video
redirects and the protobuf player answer, and is kept for ten minutes. Leave the field empty to
use YouTube directly, as before. Public instances often refuse requests from outside their own
network, so an instance of your own is the reliable choice.

In this fork, the 360p redirect goes straight to the instance's progressive `formatStreams` URL
(usually itag 18), so the legacy 4.1.23 client receives a plain MP4 instead of a googlevideo
redirect. That is the path that makes playback work without a PO token.

> The bundled 0.5 APK predates the SABR client; the SABR section below describes current
> upstream main and is kept for reference.

**SABR** is a playback format of its own, for the apps from version 11. It is how YouTube's own
apps fetch media today: instead of a link to a file, the server is asked over `POST` which
streams are wanted and from which moment, and answers with a stream of parts (UMP) carrying the
pieces of a fragmented MP4. The proxy speaks that protocol itself (`SabrClient`, following
yt2009's `yt2009sabr.js` and the UMP reader it is based on), writes both streams to this phone
and hands the app one file put together out of them by the muxer this proxy already had. The
request is made as an iPhone, because that is the client the server still serves without a
proof-of-origin token; the settings of the stream (`videoPlaybackUstreamerConfig`) and the
address (`serverAbrStreamingUrl`) come from that client's player answer, and every answer says
where its pieces belong, so a piece that is sent twice is written once. Every quality the video
has is offered, each one a link of its own (`?sabr=1&q=720`).

It reads the video before playback starts - a few seconds for a three-minute one - and it runs
into the same wall as the direct links: **without a proof-of-origin token the server serves only
the first minute** of a longer video, which is what the token below is for. It says so itself, in the policy message of its answer
(`60000` ms), and asking again from a later moment, with the cookie of the previous answer, or
with a fresh player answer, brings nothing; the other clients (`ANDROID_VR`, `TVHTML5`) are
refused the player answer altogether. A video that cannot be read in full therefore falls back
to the plain link, which is also why an Invidious instance remains the way to play a whole video
above 360p.

The **Playback format** setting gains **Select in app** while an Invidious instance is entered
**or** the phone mints a proof-of-origin token (Android 6 and newer), because both are ways to
read a stream above 360p to its end; with a token the qualities come from YouTube's own answer
and the quality chosen in the app is muxed out of YouTube's own streams, with no instance in
between. The player
answer then lists every quality the instance has (360p straight from YouTube, the higher ones
muxed by this proxy), so the choice is made in the app's own quality menu. A link this proxy
writes carries the quality in `?q=720`; the legacy clients can ask with `fmt=22` instead. The
itags and quality names are YouTube's own for each height (17, 36, 18, 59, 22, 37). The formats
are listed from 144p upwards and carry the sort key (field 31) the apps order them by: they sort
the list and then drop every entry whose quality is lower than the one before it, so a list that
falls leaves a single item and no menu at all. With a fixed format in the settings only that one
format is sent, so the app cannot land on anything else.

Every player answer also carries the sound of the video on its own, because without it the apps
stop at the lock screen. They keep two lists of formats and read a different one for each case:
playing on screen uses the plain list (`streamingData` field 2), playing in the background the
adaptive list (field 3), where only itag 139 or 140 is accepted - with an audio file in the plain
list alone the log says `Audio not supported/available. supportedAudioItags=[139, 140]
formatStreams=[]`. So the answer names it in both: in the adaptive list with the ranges of its
header and of its index and with its length (fields 9, 10 and 12), which is what the background
player reads the file with. The stream is the instance's when an instance is set, otherwise
YouTube's own audio stream; if neither has one, the 360p file is named instead, which plays even
though it brings its video along. The audio is always the original track - an answer lists one
stream per dubbed language and only the link says which is which (`xtags=acont=original` against
`acont=dubbed:lang=pl`), so a Polish video is no longer played with its English AI dub.

**Show comments** in the app puts them under the video for apps from version 12, and is on by
default. They are fetched next to the watch page and waited for at most four seconds, so a video
with slow comments still opens at once.

**Comments** come after the related videos, under a `shelfHeaderRenderer` of their own that says
"Comments", and they are the end of the watch page: the one continuation token of the section
list goes to them instead of to the related videos, so the related list stays at the page it was
sent with and scrolling to the bottom carries on through the comments. The answer to that token
is a `sectionListContinuation` holding an item section of `commentThreadRenderer` (`62285833`),
each with a `commentRenderer` (`62285947`) whose author is field 1, the picture field 2, the
author's channel field 3, the text field 4 and the time field 28 - the numbers come from the
app's own presenter. Twenty comments per page, with the token for the next ones, and the list
goes on for as long as YouTube has more: what has been read is kept with YouTube's token for the
comments behind it, so a page is one request instead of reading every page from the first one
again - which is what made the phone stutter the moment the list reached the comments. The page
after the one on screen is read ahead on the prefetch pool, and whether the list ends is asked of
YouTube rather than guessed from the page just sent. The data is the same lookup the GData
comment feed uses, which today means YouTube's comment entities rather than the old renderers. With comments switched off the token stays with the related videos and
that list is the endless one again.

Every section is its own entry of the section list. The app reads an entry as a single renderer
and merges what arrives inside one of them, so sections written into the same entry become one
section and two headers become a single header.

**Playing on by itself** works through the two things the apps build their playback queue from,
both next to the results of the watch page:

- The **queue of a playlist** (`playlistPanelRenderer`, `50631000`, in field 2 of
  `singleColumnWatchNextResults`): its title is field 1, the entries field 2, the entry playing
  field 3, the playlist field 5 and how long it is field 6; the name also goes in field 7 as a
  formatted string and "N videos - channel" in fields 16 and 17, which is what the later apps
  draw under it. Each entry is a `playlistPanelVideoRenderer` (`51779701`)
  with the title in field 1, the thumbnail in 3, the channel in 4, "this one is playing" in 6,
  its watch endpoint in 7, the length in 9 and the video in 10. The app turns those entries into
  its own queue (`ups`, `gwf`) and walks down it, so the next video of a playlist starts when one
  ends, and tapping an entry jumps to it. The watch endpoints carry the playlist and the place in
  it, which is what the apps send back in fields 4 and 7 of the next `/next` request, so the
  queue survives every move; the proxy reads the place from there and falls back to looking the
  video up in the playlist when a playlist changed in between. Mixes (`RD...`) are left out:
  YouTube makes them up for one video and they cannot be read as a playlist.
- The **autoplay set** (`autoplayRenderer`, `46659098`, field 3): the app reads the set whose
  mode is 1 and takes the endpoint in field 2 for AUTOPLAY, field 3 for the next button, field 4
  for the previous one and the `111631903` renderer in field 5 for AUTONAV - the move it makes by
  itself. A video on its own is sent fields 2 and 5 only, and deliberately not 3 and 4: the app
  draws the buttons that step forwards and backwards beside the play button as soon as it has
  those endpoints, and outside a list there is nothing to step to. Inside a playlist all four
  are sent, which is where those buttons belong.

The **Autoplay switch** is the app's own, and the apps from version 11 get it. "Up next" with
the switch on its right is the header of a `shelfRenderer` (`51845067`) that carries the related
videos themselves: its title is field 1, its contents field 5 (`57988071`, the same shelf the
channel pages use) and the `toggleButtonRenderer` (`79971800`) field 30. The videos have to be
inside it - the app's section-list model (`tqx`) reads a shelf of that list only through its
contents and drops a shelf that carries none, which is why a header sent on its own never
appeared. The app draws the toggle as a `Switch` and both reads and writes its own autonav
setting with it (`hvu`, `fso`), so only the name of the switch is sent and the state belongs to
the app - which is why there is no autoplay setting in the proxy. Older apps get the plain
section of related videos they have always had.

The **Community tab** of a channel is served to the apps from version 11 on. The posts come
from the channel's Posts tab (`browse` with `params` `EgVwb3N0c_IGBAoCSgA=`), where each one is a
`backstagePostThreadRenderer` with the text, who wrote it, when, the likes and what is attached.
The apps have no renderer of their own for a post, so they are sent as the renderer those apps
draw a comment with - `commentThreadRenderer` (`62285833`) around a `commentRenderer`
(`62285947`) - which is what the 2017 app does itself: its presenter (`rai`) draws both with the
`backstage_post` layout and reads the picture of a post out of the attachment in field 24
(`backstageImageRenderer`, `120744665`). Twenty posts, loaded next to the header, the uploads and
the playlists; a channel without posts simply has no such tab.

**Subtitles** are served to every app, and **Offer subtitles** in the settings turns them off.
The player answer carries the tracks of the video
(`playerCaptionsTracklistRenderer`, `51621377`, in field 10): the link is field 1, the name field
2, the vssId field 3 and the language field 4 - the app fetches that link exactly as it is
(`abaq` of YouTube 12.45.56 builds the request straight from it), so it points back at this proxy
at `/api/timedtext`. YouTube answers with `<timedtext format="3"><p t="1360" d="1680">` today,
and the apps read `<transcript><text start="1.36" dur="1.68">` (`/transcript/text` of their
parser, class `abar`), so the cues are turned around here, the words an automatic track splits
into `<s>` pieces are put back into one line, and the result is kept on the phone for a day. The
same tracks are also served as the GData caption feed for the older apps. The tracks go with
the audio track they belong to (field 2 of the tracklist, with the places of the subtitle tracks
in it): the app reads the subtitles of a video out of that one, and a tracklist without it is a
`NullPointerException` in `abco.b()` the moment a video starts.

The row under a video is Like, Dislike, Share and Save, and from **version 14** a **Download**
button between Share and Save (icon `147`, one the app has a drawable for). The older apps do
not get it, because their row has no place for a fifth button.

The **Share** button under a video opens the system share sheet: its endpoint (`106983893`) is an
ACTION_SEND intent spelled out as a message - the extras, the type and the chooser title - which
the app puts together itself.

**Clear cache** in the app empties everything the proxy keeps: the feeds, search results,
playlists, channel profiles, player answers and protobuf answers in memory, and the files under
the app's cache directory. Settings and a crash report waiting to be sent are kept, so the next
request simply asks YouTube again. Use it when a feed shows outdated or broken data.

The app copies `app/src/main/assets/config.json` into its private app storage on
first launch. The generated private `config.json` can be edited on a rooted or
debuggable device to change the listening port or Innertube settings.

The optional YouTube Data API v3 key can be entered in the app. It is stored
locally and can be used for popular feeds and batched titles, full descriptions,
view counts, and like counts. Without a valid key, video feeds request full
metadata from Innertube in parallel and load like counts from the public Return
YouTube Dislike API, with local caching and a short wait limit to keep responses
suitable for older devices. Channel upload feeds also preserve the channel name
provided by the video when an uploads response omits channel metadata. YouTube
may still omit metadata or reject a request, in which case unavailable fields
remain blank or use the values present in the channel feed.

Malformed feed results are skipped: video IDs must be 11 valid YouTube ID
characters, and each entry must have a title and channel identity. A standard
thumbnail URL is used when the response omits a thumbnail. Video descriptions
and counts may legitimately be empty or zero.

Do not put personal API keys, signing keys, or other secrets into source files
or commit them to GitHub.

## A home feed of someone's own

The apps of today fill their home screen from the account that is signed in. There is no account
here, so the proxy keeps what this phone searched for and which videos it opened - in
`files/taste.json`, and nowhere else - and once there have been three searches the home feed is
built out of them: the three newest searches are asked for again, the video last opened brings
its related videos along, and the chart fills the rest. The sources take turns, so the feed is
not one search followed by another, and it is kept for fifteen minutes under a key that changes
with every new search. **Clear cache** forgets it and the feed goes back to the plain chart.

## The proof-of-origin token

YouTube serves the first minute of a video to a client it cannot place, and the whole of it to
one that proves itself. The proof is made by a program of YouTube's own that only runs in a
browser, so from **Android 6** on the proxy runs it in a hidden WebView: `PoTokenMinter` loads
`assets/po_token.html` with `www.youtube.com` as its address, so the page's requests are
same-origin, and the page then does what the published protocol says - `POST /api/jnn/v1/Create`
with the request key, a challenge that comes back as one scrambled string (every byte moved
along by 97, and what comes out is `[messageId, script, url, hash, program, globalName, ...]`),
the script run so the program registers itself under that name, its snapshot handed to
`POST /api/jnn/v1/GenerateIT`, and the integrity token that answers used to mint a token bound to
one identifier. Two are used, as the protocol wants: one bound to the **visitor** of this session, which goes
into the player request as `serviceIntegrityDimensions.poToken`, travels on every stream link as
`pot=`, and makes the requests carry that same visitor id in `X-Goog-Visitor-Id`; and one bound
to the **video**, which goes into the media request of SABR. With a token in hand the
browser-like clients are tried first for the muxer, because a token belongs to a browser session
and it is their links it opens.
Tokens are kept for six hours. **Mint a proof-of-origin token** in the settings turns it off, and
it is off by itself on anything older than Android 6, whose browser cannot run the program.

## Memory on an old phone

A YouTube answer is a megabyte of JSON and holding one costs several times that while it is
parsed, so what decides whether a phone of 2013 runs out of memory is how many lookups run at
once and how many answers are kept. `MemoryBudget` reads the heap the phone actually gives the
app (`Runtime.maxMemory()`) and halves the pools and quarters the caches below 112 MB; the
lookups a request fans out run in a pool with a queue in front of it, while reading the next page
of a list ahead has a small pool of its own that throws work away rather than make a request wait
for it. `android:largeHeap` asks for the bigger heap where there is one, Android's low-memory
callbacks let go of everything held in memory (the files stay), and the protobuf answers are kept
on disk as the bytes they are instead of base64 text, which used to cost a third more room and
turn every read into a string twice the size of the answer.

## Project layout

Fork artifacts in this repository:

- `app/` — proxy source; the fork changes are already applied to it.
- `patches/youtube/` — files copied over a stock YouTube 4.1.23 tree.
- `tools/align_apk.py` — ZIP realignment helper for the targetSdk 33 proxy APK.
- `tools/protoc_java.py` — upstream protobuf generator.
- `README.md`, `LICENCE.MD`.

Release assets (not committed; see [Ready-to-install APKs](#ready-to-install-apks)):

- `youtube_patched_signed.apk`
- `ytproxy_patched_signed.apk`

The local test keystore (`ytpatch.keystore`) is intentionally not committed.
Create your own as shown in [Prerequisites](#prerequisites) if you rebuild.

Upstream project layout (for reference):

- `app/src/main/java/` — Android app and proxy implementation.
- `app/src/main/assets/` — default configuration and XML feed templates.
- `app/src/main/proto/` — protobuf messages of the Innertube API.
- `app/src/main/java/com/viitube/proxy/proto/` — Java code generated from them.
- `gradle/wrapper/` — pinned Gradle Wrapper.

## Credits

- Upstream project: [Basket5125/YoutubeLocalProxy](https://github.com/Basket5125/YoutubeLocalProxy) (MIT).
- Protobuf message layouts: [Basket5125/gdatav2innertube](https://github.com/Basket5125/gdatav2innertube).
- [Invidious](https://invidious.io/) and the public instances that serve progressive playback.
- [apktool](https://apktool.org/), [uber-apk-signer](https://github.com/patrickfav/uber-apk-signer), and Android platform-tools.
- Fork-specific patches, rebuilds, and device testing: the fork maintainers.

## License

This project is licensed under the MIT License - see the [LICENCE.MD](LICENCE.MD) file for details.
The upstream project is Copyright (c) 2026; the fork modifications are released under the
same MIT terms.
