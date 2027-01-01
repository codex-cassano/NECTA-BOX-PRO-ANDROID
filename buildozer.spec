[app]
title = NECTA BOX PRO
package.name = nectaboxpro
package.domain = com.codexcassano

source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,json,txt

version = 4.0

requirements = python3,kivy,android,plyer,certifi,openssl

orientation = portrait
fullscreen = 0

icon.filename = %(source.dir)s/assets/icon.png

android.presplash_color = #0E1321
android.permissions = INTERNET,ACCESS_NETWORK_STATE,POST_NOTIFICATIONS
android.api = 33
android.minapi = 21
android.ndk_api = 21
android.archs = arm64-v8a
android.allow_backup = True

# (str) Application logging level (debug, info, warn, error, critical)
log_level = 2

[buildozer]
log_level = 2
warn_on_root = 1
