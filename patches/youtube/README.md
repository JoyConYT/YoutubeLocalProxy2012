# YouTube 4.1.23 patch files

These are the files changed from the stock YouTube 4.1.23 APK to produce
`youtube_patched_signed.apk`. The paths match the decompiled APK tree, so they
can be copied over it directly.

What they change:

- `AndroidManifest.xml` — package `com.google.android.youtubeold`, `targetSdkVersion 24`,
  `android:usesCleartextTraffic="true"`, and the absolute
  `android.app.default_searchable` component that fixes in-app search.
- `res/xml/searchable.xml` — suggestion authority changed to match the renamed package.
- `smali/.../GDataRequestFactory.smali` — all legacy GData traffic goes to
  `http://127.0.0.1:8080`, with the authority set through `encodedAuthority()`.
- `smali/.../GDataRequest.smali` — signed-in requests keep the local
  `http://` URI instead of rewriting it to `https://`, which used to break the
  account login and the signed-in feeds.
- `smali/.../core/b/j.smali` — device registration goes to
  `http://127.0.0.1:8080/youtube/accounts/registerDevice`.

Apply them to a freshly decompiled stock APK:

```sh
apktool d youtube_4.1.23.apk -o youtube_4.1.23
cp -a patches/youtube/. youtube_4.1.23/
apktool b youtube_4.1.23 -o youtube_patched.apk
jarsigner -keystore ytpatch.keystore -storepass android -keypass android \
  -signedjar youtube_patched_signed.apk youtube_patched.apk ytpatch
```

The APK is signed with a local test key. Rebuilding with a different key requires
uninstalling the previous client first.
