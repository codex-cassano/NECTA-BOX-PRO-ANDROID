import os
import threading
from datetime import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.video import VideoPlayer
from kivy.utils import platform

import sync_core

BG = (0.055, 0.075, 0.115, 1)
CARD = (0.10, 0.13, 0.19, 1)
CARD_NEW = (0.12, 0.22, 0.28, 1)
ACCENT = (0.086, 0.56, 0.77, 1)
GREEN = (0.086, 0.545, 0.41, 1)
PURPLE = (0.475, 0.314, 0.91, 1)
TEXT = (0.93, 0.95, 0.98, 1)
MUTED = (0.60, 0.66, 0.75, 1)

MIME_BY_EXT = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".txt": "text/plain",
}


def make_button(text, bg, width=None, height=dp(42), font_size=14):
    kwargs = {}
    if width is not None:
        kwargs = {"size_hint": (None, None), "width": width, "height": height}
    button = Button(
        text=text,
        background_normal="",
        background_color=bg,
        color=TEXT,
        bold=True,
        font_size=sp(font_size),
        **kwargs
    )
    return button


class NectaBoxApp(App):
    def build(self):
        self.title = "NECTA BOX PRO"
        self.tab = "materials"
        self.syncing = False
        self.state = sync_core.load_state(self.user_data_dir)

        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))

        header = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(52), spacing=dp(8))
        title_box = BoxLayout(orientation="vertical")
        title_box.add_widget(Label(
            text="NECTA BOX PRO", bold=True, font_size=sp(21), color=TEXT,
            halign="left", valign="middle", text_size=(dp(150), None)
        ))
        self.status_label = Label(
            text="Connecting...", font_size=sp(11), color=MUTED,
            halign="left", valign="middle", text_size=(dp(210), None)
        )
        title_box.add_widget(self.status_label)
        header.add_widget(title_box)
        self.sync_btn = make_button("SYNC", ACCENT, width=dp(82), height=dp(40))
        self.sync_btn.bind(on_release=lambda *_: self.start_sync(auto=False))
        header.add_widget(self.sync_btn)
        root.add_widget(header)

        tabs = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(42), spacing=dp(6))
        self.tab_buttons = {}
        for key, label in (("materials", "MATERIALS"), ("announcements", "ANNOUNCEMENTS"), ("notifications", "ALERTS")):
            btn = make_button(label, CARD, height=dp(40), font_size=12)
            btn.size_hint = (1, None)
            self.tab_buttons[key] = btn
            btn.bind(on_release=lambda _b, k=key: self.switch_tab(k))
            tabs.add_widget(btn)
        root.add_widget(tabs)

        self.scroll = ScrollView(do_scroll_x=False)
        self.list_box = GridLayout(cols=1, spacing=dp(8), padding=dp(4), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.scroll.add_widget(self.list_box)
        root.add_widget(self.scroll)

        self.refresh_ui()
        Clock.schedule_once(lambda *_: self.start_sync(auto=True, quiet=True), 1.2)
        Clock.schedule_interval(self._auto_tick, 600)
        return root

    # ------------------------------------------------------------ helpers

    def _auto_tick(self, *_):
        self.start_sync(auto=True, quiet=True)
        return True

    def make_card(self, text, bg=CARD, on_release=None, font_size=13):
        card = Button(
            text=text, halign="left", valign="middle",
            background_normal="", background_color=bg, color=TEXT,
            font_size=sp(font_size), size_hint=(1, None), height=dp(60),
            padding=(dp(12), dp(10)),
        )
        card.bind(width=lambda inst, w: setattr(inst, "text_size", (w - dp(24), None)))
        card.bind(texture_size=lambda inst, size: setattr(inst, "height", max(dp(56), size[1] + dp(24))))
        if on_release is not None:
            card.bind(on_release=on_release)
        return card

    def show_popup(self, title, message):
        content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        content.add_widget(Label(text=message, halign="center", valign="middle", color=TEXT, font_size=sp(14)))
        close = make_button("OK", ACCENT, height=dp(40))
        close.size_hint = (1, None)
        content.add_widget(close)
        popup = Popup(title=title, content=content, size_hint=(0.9, 0.4), title_color=TEXT, background_color=BG)
        close.bind(on_release=lambda *_: popup.dismiss())
        popup.open()

    def switch_tab(self, key):
        self.tab = key
        if key == "notifications":
            self.state = sync_core.mark_all_read(self.user_data_dir)
        self.refresh_ui()

    def refresh_ui(self):
        unread = sync_core.unread_count(self.state)
        for key, btn in self.tab_buttons.items():
            if key == "notifications":
                btn.text = f"ALERTS ({unread})" if unread else "ALERTS"
            btn.background_color = ACCENT if key == self.tab else CARD
        self.status_label.text = self._status_text()
        self.list_box.clear_widgets()

        if self.tab == "materials":
            self._fill_materials()
        elif self.tab == "announcements":
            self._fill_announcements()
        else:
            self._fill_notifications()

    def _status_text(self):
        last = self.state.get("last_sync") or ""
        if self.syncing:
            return self.status_label.text
        if last:
            return f"Last sync: {last[5:16]}"
        return "Not synced yet"

    def _empty(self, message):
        self.list_box.add_widget(self.make_card(message, bg=CARD, font_size=13))

    def _size_text(self, size):
        try:
            size = int(size or 0)
        except Exception:
            size = 0
        if size >= 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} MB"
        if size >= 1024:
            return f"{size / 1024:.0f} KB"
        return f"{size} B"

    def _fill_materials(self):
        items = sorted(
            self.state.get("materials", {}).values(),
            key=lambda m: m.get("date_added", ""),
            reverse=True,
        )
        if not items:
            self._empty("No materials yet.\nConnect to the internet and tap SYNC.")
            return
        for item in items:
            path = item.get("file_path", "")
            ready = bool(path) and os.path.isfile(path)
            ctype = (item.get("content_type") or item.get("category") or "file").upper()
            line1 = item.get("title") or "Material"
            line2 = f"{ctype}  •  {self._size_text(item.get('size'))}"
            if not ready:
                line2 += "  •  Not downloaded (tap to sync)"
            desc = (item.get("description") or "").strip()
            text = f"{line1}\n{line2}"
            if desc:
                text += f"\n{desc}"
            card = self.make_card(text, bg=CARD if ready else CARD_NEW)
            card.bind(on_release=lambda _b, it=item: self.open_material(it))
            self.list_box.add_widget(card)

    def _fill_announcements(self):
        items = sorted(
            self.state.get("announcements", {}).values(),
            key=lambda a: a.get("date_updated") or a.get("date_created") or "",
            reverse=True,
        )
        if not items:
            self._empty("No announcements yet.")
            return
        for item in items:
            text = f"{item.get('title', 'Announcement')}\n{item.get('message', '')}\n{item.get('author', 'Admin')}  •  {item.get('date_updated') or item.get('date_created', '')}"
            self.list_box.add_widget(self.make_card(text))

    def _fill_notifications(self):
        items = list(reversed(self.state.get("notifications", [])))
        if not items:
            self._empty("No alerts yet.\nNew materials and announcements will appear here.")
            return
        for item in items:
            text = f"{item.get('title', 'Update')}\n{item.get('message', '')}\n{item.get('date', '')}"
            self.list_box.add_widget(self.make_card(text, bg=CARD_NEW if not item.get("read") else CARD))

    # ------------------------------------------------------------ sync

    def _progress(self, message):
        Clock.schedule_once(lambda *_: setattr(self.status_label, "text", message), 0)

    def start_sync(self, auto=False, quiet=False):
        if self.syncing:
            return
        self.syncing = True
        self.sync_btn.disabled = True
        if not quiet:
            self.status_label.text = "Checking GitHub..."

        def worker():
            try:
                result = sync_core.sync(self.user_data_dir, progress=self._progress)
            except sync_core.SyncError as exc:
                result = {"error": str(exc)}
            except Exception as exc:
                result = {"error": f"Sync failed: {exc}"}
            Clock.schedule_once(lambda *_: self._sync_done(result, auto), 0)

        threading.Thread(target=worker, daemon=True).start()

    def _sync_done(self, result, auto):
        self.syncing = False
        self.sync_btn.disabled = False
        self.state = sync_core.load_state(self.user_data_dir)
        if "error" in result:
            self.status_label.text = result["error"]
            if not auto:
                self.show_popup("Sync failed", result["error"])
            return
        new_count = result.get("new_materials", 0) + result.get("new_announcements", 0)
        errors = result.get("errors") or []
        self.status_label.text = f"Synced {datetime.now().strftime('%H:%M')}  •  {new_count} new"
        self.refresh_ui()
        if new_count:
            self.system_notify(
                "NECTA BOX PRO",
                f"New content available: {new_count} item(s). Open the app to view.",
            )
            if not auto:
                self.show_popup(
                    "Sync complete",
                    f"New materials: {result.get('new_materials', 0)}\n"
                    f"New announcements: {result.get('new_announcements', 0)}",
                )
        elif not auto:
            if errors:
                self.show_popup("Sync finished with warnings", "\n".join(errors[:5]))
            else:
                self.show_popup("Sync complete", "Everything is up to date.")

    def system_notify(self, title, message):
        try:
            from plyer import notification
            notification.notify(title=title, message=message, timeout=5, app_name="NECTA BOX PRO")
        except Exception:
            pass

    # ------------------------------------------------------------ open files

    def open_material(self, item):
        path = item.get("file_path", "")
        if not path or not os.path.isfile(path):
            self.show_popup("Not downloaded", "This item is not on this device yet.\nConnect to the internet and tap SYNC.")
            return
        ext = os.path.splitext(path)[1].lower()
        if (item.get("content_type") or "").lower() == "video" or ext in (".mp4", ".3gp", ".mkv", ".webm", ".mov"):
            self.play_video(path, item.get("title", "Video"))
            return
        if platform == "android":
            try:
                self._android_open(path, MIME_BY_EXT.get(ext))
            except Exception as exc:
                self.show_popup("Cannot open file", str(exc))
        else:
            try:
                os.startfile(path)
            except Exception as exc:
                self.show_popup("Cannot open file", str(exc))

    def play_video(self, path, title):
        player = VideoPlayer(source=path, state="play", options={"eos": "stop"}, allow_stretch=True)
        box = BoxLayout(orientation="vertical", spacing=dp(6))
        box.add_widget(player)
        close = make_button("CLOSE", CARD, height=dp(40))
        close.size_hint = (1, None)
        box.add_widget(close)
        popup = Popup(title=title, content=box, size_hint=(0.96, 0.9), title_color=TEXT, background_color=BG)

        def stop(*_):
            try:
                player.state = "stop"
            except Exception:
                pass

        close.bind(on_release=lambda *_: popup.dismiss())
        popup.bind(on_dismiss=stop)
        popup.open()

    def _android_open(self, path, mime):
        from android import mActivity
        from jnius import autoclass
        StrictMode = autoclass("android.os.StrictMode")
        Builder = autoclass("android.os.StrictMode$VmPolicy$Builder")
        StrictMode.setVmPolicy(Builder().build())
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        File = autoclass("java.io.File")
        intent = Intent(Intent.ACTION_VIEW)
        uri = Uri.fromFile(File(path))
        if mime:
            intent.setDataAndType(uri, mime)
        else:
            intent.setData(uri)
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        mActivity.startActivity(intent)


if __name__ == "__main__":
    NectaBoxApp().run()
